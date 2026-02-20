#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Script para verificar la conexión a Firebase/Firestore
"""

import sys
import os
from pathlib import Path

# Agregar el directorio raíz al path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

def verify_firebase():
    """Verifica la conexión a Firebase"""
    try:
        print("🔍 Verificando configuración de Firebase...")
        
        # Verificar si existe el archivo de credenciales
        project_root = Path(__file__).parent.parent
        cred_paths = [
            Path(project_root / "credentials" / "firebase-service-account.json"),
            Path(project_root / "app" / "credentials" / "firebase-service-account.json"),
            Path(os.getenv("GOOGLE_APPLICATION_CREDENTIALS", "")),
            Path(os.getenv("FIREBASE_CREDENTIALS_PATH", "")),
        ]
        
        found = False
        for path in cred_paths:
            if path and path.exists():
                print(f"✅ Archivo de credenciales encontrado: {path}")
                found = True
                break
        
        if not found:
            print("❌ No se encontró archivo de credenciales")
            print("   Buscando en:")
            for path in cred_paths:
                if path:
                    print(f"   - {path}")
            print("\n📝 Por favor, descarga las credenciales desde Firebase Console")
            print("   Ver: FIREBASE_CREDENTIALS_GUIDE.md")
            return False
        
        # Intentar conectar a Firestore
        print("\n🔌 Intentando conectar a Firestore...")
        from app.database import get_firestore_client
        
        db = get_firestore_client()
        print("✅ Conexión exitosa a Firestore!")
        
        # Probar una operación simple
        print("\n🧪 Probando operación de lectura...")
        test_collection = db.collection("_test")
        test_collection.limit(1).stream()
        print("✅ Operación de lectura exitosa!")
        
        print("\n✅ Firebase está configurado correctamente!")
        return True
        
    except FileNotFoundError as e:
        print(f"❌ Error: Archivo no encontrado - {e}")
        print("\n📝 Por favor, descarga las credenciales desde Firebase Console")
        print("   Ver: FIREBASE_CREDENTIALS_GUIDE.md")
        return False
    except Exception as e:
        print(f"❌ Error conectando a Firebase: {e}")
        print("\n💡 Posibles soluciones:")
        print("   1. Verifica que el archivo de credenciales es válido")
        print("   2. Verifica que tienes conexión a internet")
        print("   3. Verifica que el proyecto de Firebase está activo")
        print("   4. Ver: FIREBASE_CREDENTIALS_GUIDE.md para más ayuda")
        return False


if __name__ == "__main__":
    success = verify_firebase()
    sys.exit(0 if success else 1)
