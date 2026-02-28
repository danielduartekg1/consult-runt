#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Servicio para procesamiento en segundo plano de registros
"""

import asyncio
import logging
from datetime import datetime
from typing import Dict, Any, Optional

from app.repositories import ProcessRepository, RecordRepository
from app.services.scraper_service import ScraperService
from app.models.process_models import ProcessStatus, ProcessType
from app.scrapers import CaptchaError, NitPlacaMismatchError

logger = logging.getLogger(__name__)

# Reintentos automáticos solo para comparendos (errores intermitentes / timeout)
COMPARENDOS_MAX_RETRIES = 3
COMPARENDOS_RETRY_DELAY_SECONDS = 3


class BatchProcessorService:
    """Servicio para procesar registros en segundo plano"""
    
    def __init__(self):
        self.process_repo = ProcessRepository()
        self.record_repo = RecordRepository()
        self.scraper_service = ScraperService()
    
    def cancel_process(self, process_id: str) -> Dict[str, Any]:
        """
        Marca un proceso como CANCELADO.
        
        No mata el hilo/loop directamente, pero el procesamiento en curso
        consulta periódicamente el estado y se detiene si detecta CANCELADO.
        
        Args:
            process_id: ID del proceso a cancelar
        
        Returns:
            Dict con el estado actualizado del proceso
        """
        process = self.process_repo.get_process(process_id)
        if not process:
            raise ValueError(f"Proceso {process_id} no encontrado")
        
        current_status = process.get("status")
        if current_status not in [ProcessStatus.PENDIENTE.value, ProcessStatus.PROCESANDO.value]:
            raise ValueError(
                f"El proceso {process_id} está en estado {current_status}. "
                f"Solo se pueden cancelar procesos en estado PENDIENTE o PROCESANDO."
            )
        
        self.process_repo.update_process(
            process_id,
            {
                "status": ProcessStatus.CANCELADO.value,
                "endDate": datetime.now(),
            },
        )
        logger.info("🛑 Proceso %s marcado como CANCELADO por el usuario", process_id)
        return self.process_repo.get_process(process_id)
    
    def enqueue_process_pending_only(self, process_id: str) -> None:
        """
        Prepara el proceso para ejecutar solo los registros pendientes, sin resetear
        los que ya están OK o ERROR. Actualiza contadores desde el estado real de los
        registros y pone el proceso en PROCESANDO. Debe usarse cuando se reinicia
        un solo registro (no cuando el usuario hace "Iniciar/Reiniciar proceso").
        """
        process = self.process_repo.get_process(process_id)
        if not process:
            raise ValueError(f"Proceso {process_id} no encontrado")
        all_records = self.record_repo.get_records(process_id)
        pending = sum(1 for r in all_records if r.get('status') == ProcessStatus.PENDIENTE.value)
        ok_count = sum(1 for r in all_records if r.get('status') == ProcessStatus.OK.value)
        err_count = sum(1 for r in all_records if r.get('status') == ProcessStatus.ERROR.value)
        self.process_repo.update_process(process_id, {
            'status': ProcessStatus.PROCESANDO.value,
            'pendingRecords': pending,
            'processedRecords': ok_count,
            'errorRecords': err_count,
            'endDate': None
        })
        logger.info(
            f"✅ Proceso {process_id} preparado para solo pendientes: "
            f"{pending} pendientes, {ok_count} OK, {err_count} errores (sin resetear registros)"
        )
    
    async def start_process(self, process_id: str) -> Dict[str, Any]:
        """
        Inicia el procesamiento de un proceso masivo.
        
        Permite reiniciar procesos en estado ERROR o OK.
        Si el proceso está en PROCESANDO, solo permite reiniciar si no hay registros pendientes.
        
        Args:
            process_id: ID del proceso a procesar
            
        Returns:
            Dict con el estado del proceso
        """
        try:
            # Obtener proceso
            process = self.process_repo.get_process(process_id)
            if not process:
                raise ValueError(f"Proceso {process_id} no encontrado")
            
            current_status = process.get('status')
            
            # Verificar estado del proceso
            if current_status == ProcessStatus.PROCESANDO.value:
                # Verificar si hay registros pendientes
                pending_records = self.record_repo.get_pending_records(process_id)
                if pending_records:
                    raise ValueError(
                        f"El proceso {process_id} ya está en estado PROCESANDO. "
                        f"Hay {len(pending_records)} registros pendientes."
                    )
                # Si no hay registros pendientes, permitir reiniciar
                logger.info(f"⚠️ Reiniciando proceso {process_id} que estaba en PROCESANDO sin registros pendientes")
            
            elif current_status not in [ProcessStatus.PENDIENTE.value, ProcessStatus.ERROR.value, ProcessStatus.OK.value, ProcessStatus.CANCELADO.value]:
                raise ValueError(
                    f"El proceso {process_id} está en estado {current_status}. "
                    f"Solo se pueden reiniciar procesos en estado PENDIENTE, ERROR, OK o CANCELADO."
                )
            
            # Si el proceso está en ERROR o OK, resetear registros pendientes para reprocesar
            if current_status in [ProcessStatus.ERROR.value, ProcessStatus.OK.value]:
                logger.info(f"🔄 Reiniciando proceso {process_id} desde estado {current_status}")
                # Resetear registros con error o procesados a PENDIENTE para reprocesar
                all_records = self.record_repo.get_records(process_id)
                for record in all_records:
                    record_status = record.get('status')
                    if record_status in [ProcessStatus.ERROR.value, ProcessStatus.OK.value]:
                        self.record_repo.update_record(
                            process_id,
                            record['id'],
                            {
                                'status': ProcessStatus.PENDIENTE.value,
                                'errorMessage': None,
                                'processedAt': None
                            }
                        )
                # Resetear contadores
                self.process_repo.update_process(process_id, {
                    'processedRecords': 0,
                    'errorRecords': 0,
                    'pendingRecords': len(all_records),
                    'endDate': None
                })
            
            # Actualizar estado a PROCESANDO
            self.process_repo.update_process(process_id, {
                'status': ProcessStatus.PROCESANDO.value
            })
            
            # Obtener registros pendientes
            pending_records = self.record_repo.get_pending_records(process_id)
            
            if not pending_records:
                # No hay registros pendientes, marcar como completado
                self.process_repo.update_process(process_id, {
                    'status': ProcessStatus.OK.value,
                    'endDate': datetime.now()
                })
                return self.process_repo.get_process(process_id)
            
            # El procesamiento se iniciará en segundo plano desde el controlador
            # usando BackgroundTasks de FastAPI
            logger.info(f"✅ Procesamiento iniciado para proceso {process_id}")
            return self.process_repo.get_process(process_id)
            
        except ValueError:
            # Re-lanzar ValueError sin modificar el estado del proceso
            raise
        except Exception as e:
            logger.error(f"❌ Error iniciando proceso {process_id}: {e}")
            # Marcar proceso como error
            try:
                self.process_repo.update_process(process_id, {
                    'status': ProcessStatus.ERROR.value,
                    'endDate': datetime.now()
                })
            except:
                pass
            raise
    
    def process_single_record_background(self, process_id: str, record_id: str):
        """
        Procesa un solo registro en segundo plano (cola independiente de "un registro").
        No toca otros registros ni resetea el proceso completo.
        
        Args:
            process_id: ID del proceso
            record_id: ID del registro a procesar
        """
        logger.info(f"▶️ [Cola 1 registro] Iniciando procesamiento para proceso {process_id}, registro {record_id}")
        try:
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
            try:
                loop.run_until_complete(self._process_single_record(process_id, record_id))
            finally:
                loop.close()
        except Exception as e:
            logger.error(f"❌ Error en procesamiento de un registro {record_id} (proceso {process_id}): {e}")
            try:
                self.record_repo.update_record(
                    process_id, record_id,
                    {'status': ProcessStatus.ERROR.value, 'errorMessage': str(e), 'processedAt': datetime.now()}
                )
                self._update_process_counters(process_id)
            except Exception:
                pass

    async def _process_single_record(self, process_id: str, record_id: str):
        """Procesa únicamente el registro indicado; no itera sobre el resto del proceso."""
        process = self.process_repo.get_process(process_id)
        if not process:
            logger.error(f"❌ Proceso {process_id} no encontrado")
            return
        record = self.record_repo.get_record(process_id, record_id)
        if not record:
            logger.error(f"❌ Registro {record_id} no encontrado")
            return
        if record.get('status') != ProcessStatus.PENDIENTE.value:
            logger.info(f"ℹ️ Registro {record_id} no está PENDIENTE (estado: {record.get('status')}), se omite")
            return

        process_type = process.get('type')
        self.record_repo.update_record(process_id, record_id, {'status': ProcessStatus.PROCESANDO.value})

        try:
            if process_type == ProcessType.RUNT.value:
                success = await self._process_runt_record(process_id, record)
            elif process_type == ProcessType.COMPARENDOS.value:
                success = await self._process_comparendo_record(process_id, record)
            else:
                raise ValueError(f"Tipo de proceso desconocido: {process_type}")
            logger.info(f"  ✅ [1 registro] Registro {record_id}: {'OK' if success else 'ERROR'}")
        except Exception as e:
            logger.error(f"  ❌ [1 registro] Registro {record_id}: {e}")
            self.record_repo.update_record(
                process_id, record_id,
                {'status': ProcessStatus.ERROR.value, 'errorMessage': str(e), 'processedAt': datetime.now()}
            )

        self._update_process_counters(process_id)
        final = self.process_repo.get_process(process_id)
        if final and final.get("status") == ProcessStatus.CANCELADO.value:
            return
        pending = final.get('pendingRecords', 0) if final else 0
        if pending == 0:
            err_count = final.get('errorRecords', 0) if final else 0
            ok_count = final.get('processedRecords', 0) if final else 0
            final_status = ProcessStatus.ERROR.value if (err_count > 0 and ok_count == 0) else ProcessStatus.OK.value
            self.process_repo.update_process(process_id, {'status': final_status, 'endDate': datetime.now()})
            logger.info(f"✅ [1 registro] Proceso {process_id} actualizado: {final_status} (sin más pendientes)")

    def process_records_background(self, process_id: str):
        """
        Procesa todos los registros pendientes del proceso en segundo plano (cola de proceso completo).
        
        Args:
            process_id: ID del proceso
        """
        logger.info(f"▶️ [Cola proceso] Iniciando procesamiento en segundo plano para proceso {process_id}")
        try:
            # Crear un nuevo event loop para ejecutar la función asíncrona
            # Esto es necesario porque BackgroundTasks ejecuta funciones síncronas
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
            try:
                loop.run_until_complete(self._process_records(process_id))
            finally:
                loop.close()
        except Exception as e:
            logger.error(f"❌ Error en procesamiento en segundo plano para proceso {process_id}: {e}")
            # Marcar proceso como error
            try:
                self.process_repo.update_process(process_id, {
                    'status': ProcessStatus.ERROR.value,
                    'endDate': datetime.now()
                })
            except:
                pass
    
    async def _process_records(self, process_id: str):
        """
        Procesa registros uno por uno.
        
        Args:
            process_id: ID del proceso
            records: Lista de registros a procesar
        """
        process_type = None
        try:
            process = self.process_repo.get_process(process_id)
            if not process:
                logger.error(f"❌ Proceso {process_id} no encontrado")
                return
            
            process_type = process.get('type')
            
            # Obtener registros pendientes
            records = self.record_repo.get_pending_records(process_id)
            
            if not records:
                logger.info(f"⚠️ No hay registros pendientes para proceso {process_id}")
                self.process_repo.update_process(process_id, {
                    'status': ProcessStatus.OK.value,
                    'endDate': datetime.now()
                })
                return
            
            total = len(records)
            logger.info(f"🔄 Proceso {process_id}: bucle de {total} registro(s) pendiente(s)")
            processed_count = 0
            error_count = 0
            
            # Procesar registro por registro
            for index, record in enumerate(records, 1):
                record_id = record.get('id', '?')
                row = record.get('row', '?')
                logger.info(f"  📌 Registro {index}/{total} (id={record_id}, fila={row}): iniciando")
                # Comprobar si el proceso fue cancelado por el usuario
                current = self.process_repo.get_process(process_id)
                if current and current.get("status") == ProcessStatus.CANCELADO.value:
                    logger.info(
                        "🛑 Procesamiento detenido para proceso %s: estado CANCELADO detectado",
                        process_id,
                    )
                    # No sobreescribir el estado en el bloque final
                    return
                try:
                    # Marcar registro como PROCESANDO
                    self.record_repo.update_record(
                        process_id,
                        record['id'],
                        {'status': ProcessStatus.PROCESANDO.value}
                    )
                    
                    # Procesar según el tipo
                    if process_type == ProcessType.RUNT.value:
                        success = await self._process_runt_record(process_id, record)
                    elif process_type == ProcessType.COMPARENDOS.value:
                        success = await self._process_comparendo_record(process_id, record)
                    else:
                        raise ValueError(f"Tipo de proceso desconocido: {process_type}")
                    
                    if success:
                        processed_count += 1
                        logger.info(f"  ✅ Registro {index}/{total}: OK")
                    else:
                        error_count += 1
                        logger.info(f"  ⚠️ Registro {index}/{total}: fallo (sin éxito)")
                    
                    # Actualizar contadores del proceso periódicamente (cada 10 registros o al final)
                    if (processed_count + error_count) % 10 == 0:
                        self._update_process_counters(process_id)
                        logger.info(
                            f"📊 Proceso {process_id}: "
                            f"{processed_count + error_count}/{total} registros procesados"
                        )
                    
                except Exception as e:
                    logger.error(f"  ❌ Registro {index}/{total} (id={record.get('id')}, fila={record.get('row')}): ERROR - {e}")
                    error_count += 1
                    try:
                        self.record_repo.update_record(
                            process_id,
                            record['id'],
                            {
                                'status': ProcessStatus.ERROR.value,
                                'errorMessage': str(e),
                                'processedAt': datetime.now()
                            }
                        )
                    except Exception as update_error:
                        logger.error(f"❌ Error actualizando registro {record.get('id')}: {update_error}")
            
            # Actualizar contadores finales
            self._update_process_counters(process_id)
            
            # Obtener estado final del proceso
            final_process = self.process_repo.get_process(process_id)
            if final_process:
                # Si el usuario canceló el proceso, respetar ese estado
                if final_process.get("status") == ProcessStatus.CANCELADO.value:
                    logger.info(
                        "🛑 Proceso %s ya estaba en estado CANCELADO al finalizar el procesamiento parcial",
                        process_id,
                    )
                    return
                final_error_count = final_process.get('errorRecords', 0)
                final_processed_count = final_process.get('processedRecords', 0)
                
                # Marcar proceso como completado
                if final_error_count > 0 and final_processed_count == 0:
                    # Todos fallaron
                    final_status = ProcessStatus.ERROR.value
                elif final_error_count > 0:
                    # Algunos fallaron pero algunos tuvieron éxito
                    final_status = ProcessStatus.OK.value  # OK con errores parciales
                else:
                    # Todos exitosos
                    final_status = ProcessStatus.OK.value
                
                self.process_repo.update_process(process_id, {
                    'status': final_status,
                    'endDate': datetime.now()
                })
                
                logger.info(
                    f"✅ Procesamiento completado para proceso {process_id}: "
                    f"{final_processed_count} procesados, {final_error_count} errores"
                )
            
        except Exception as e:
            logger.error(f"❌ Error en procesamiento de registros para proceso {process_id}: {e}")
            self.process_repo.update_process(process_id, {
                'status': ProcessStatus.ERROR.value,
                'endDate': datetime.now()
            })
    
    async def _process_runt_record(self, process_id: str, record: Dict[str, Any]) -> bool:
        """
        Procesa un registro RUNT llamando al scraper.
        Validaciones: placa y nit obligatorios (no consultar API si faltan).
        """
        try:
            placa = (record.get('placa') or '').strip()
            nit = (record.get('nit') or '').strip()
            if not placa:
                self.record_repo.update_record(
                    process_id, record['id'],
                    {'status': ProcessStatus.ERROR.value, 'errorMessage': 'La placa es obligatoria', 'processedAt': datetime.now()}
                )
                return False
            if not nit:
                self.record_repo.update_record(
                    process_id, record['id'],
                    {'status': ProcessStatus.ERROR.value, 'errorMessage': 'El NIT es obligatorio', 'processedAt': datetime.now()}
                )
                return False

            # Llamar al scraper RUNT (ejecutar en thread pool para no bloquear)
            loop = asyncio.get_event_loop()
            resultado = await loop.run_in_executor(
                None,
                self.scraper_service.ejecutar_runt,
                placa,
                nit
            )
            
            # Actualizar registro como OK
            self.record_repo.update_record(
                process_id,
                record['id'],
                {
                    'status': ProcessStatus.OK.value,
                    'processedAt': datetime.now(),
                    'rawResponse': resultado  # Guardar respuesta completa
                }
            )
            
            return True
            
        except CaptchaError as e:
            error_msg = f"Error de captcha: {str(e)}"
            self.record_repo.update_record(
                process_id,
                record['id'],
                {
                    'status': ProcessStatus.ERROR.value,
                    'errorMessage': error_msg,
                    'processedAt': datetime.now()
                }
            )
            return False
            
        except NitPlacaMismatchError as e:
            error_msg = f"NIT y placa no coinciden: {str(e)}"
            self.record_repo.update_record(
                process_id,
                record['id'],
                {
                    'status': ProcessStatus.ERROR.value,
                    'errorMessage': error_msg,
                    'processedAt': datetime.now()
                }
            )
            return False
            
        except Exception as e:
            error_msg = f"Error al consultar API: {str(e)}"
            self.record_repo.update_record(
                process_id,
                record['id'],
                {
                    'status': ProcessStatus.ERROR.value,
                    'errorMessage': error_msg,
                    'processedAt': datetime.now()
                }
            )
            return False
    
    async def _process_comparendo_record(self, process_id: str, record: Dict[str, Any]) -> bool:
        """
        Procesa un registro Comparendos. Validaciones: placa obligatoria;
        municipalidad debe estar en la lista de ciudades con portal (medellin, barranquilla, itagui, envigado).
        Siempre se consulta SIMIT; además se consulta el portal de la municipalidad si aplica.
        """
        try:
            placa = (record.get('placa') or '').strip()
            municipalidad = (record.get('municipalidad') or '').strip().lower()
            if not placa:
                self.record_repo.update_record(
                    process_id, record['id'],
                    {'status': ProcessStatus.ERROR.value, 'errorMessage': 'La placa es obligatoria', 'processedAt': datetime.now()}
                )
                return False
            # Municipalidades válidas para consulta adicional (medellin, barranquilla, itagui, envigado). SIMIT siempre.
            from app.services.zoho_sync_service import MUNICIPALIDADES_VALIDAS
            if municipalidad and municipalidad not in MUNICIPALIDADES_VALIDAS:
                self.record_repo.update_record(
                    process_id, record['id'],
                    {'status': ProcessStatus.ERROR.value, 'errorMessage': f'Municipalidad "{municipalidad}" no soportada. Use: medellin, barranquilla, itagui, envigado.', 'processedAt': datetime.now()}
                )
                return False

            # Siempre usar SIMIT para Comparendos. Reintento automático ante errores intermitentes.
            loop = asyncio.get_event_loop()
            last_error = None
            for intento in range(1, COMPARENDOS_MAX_RETRIES + 1):
                try:
                    resultado = await loop.run_in_executor(
                        None,
                        self.scraper_service.ejecutar_simit,
                        placa
                    )
                    # Resultado válido (0 o más comparendos)
                    self.record_repo.update_record(
                        process_id,
                        record['id'],
                        {
                            'status': ProcessStatus.OK.value,
                            'processedAt': datetime.now(),
                            'rawResponse': resultado
                        }
                    )
                    if intento > 1:
                        logger.info("Comparendos placa %s: éxito en reintento %d", placa, intento)
                    return True
                except Exception as e:
                    last_error = e
                    logger.warning(
                        "Comparendos placa %s intento %d/%d falló: %s",
                        placa, intento, COMPARENDOS_MAX_RETRIES, e
                    )
                    if intento < COMPARENDOS_MAX_RETRIES:
                        await asyncio.sleep(COMPARENDOS_RETRY_DELAY_SECONDS)

            error_msg = f"Error al consultar API (reintentos agotados): {str(last_error)}"
            self.record_repo.update_record(
                process_id,
                record['id'],
                {
                    'status': ProcessStatus.ERROR.value,
                    'errorMessage': error_msg,
                    'processedAt': datetime.now()
                }
            )
            return False
            
        except Exception as e:
            error_msg = f"Error al consultar API: {str(e)}"
            self.record_repo.update_record(
                process_id,
                record['id'],
                {
                    'status': ProcessStatus.ERROR.value,
                    'errorMessage': error_msg,
                    'processedAt': datetime.now()
                }
            )
            return False
    
    def _update_process_counters(self, process_id: str):
        """
        Actualiza los contadores del proceso basándose en los registros.
        
        Args:
            process_id: ID del proceso
        """
        try:
            counts = self.record_repo.count_records_by_status(process_id)
            
            processed = counts.get(ProcessStatus.OK.value, 0) + counts.get(ProcessStatus.ERROR.value, 0)
            pending = counts.get(ProcessStatus.PENDIENTE.value, 0) + counts.get(ProcessStatus.PROCESANDO.value, 0)
            errors = counts.get(ProcessStatus.ERROR.value, 0)
            
            self.process_repo.update_process_counters(
                process_id,
                processed_records=processed,
                pending_records=pending,
                error_records=errors
            )
            
        except Exception as e:
            logger.error(f"❌ Error actualizando contadores para proceso {process_id}: {e}")
