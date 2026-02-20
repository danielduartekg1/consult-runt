#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Modelos Pydantic para usuarios y autenticación
Coinciden con los modelos TypeScript del frontend
"""

from pydantic import BaseModel, EmailStr, Field
from typing import Optional, Literal
from datetime import datetime
from enum import Enum


class UserRole(str, Enum):
    """Roles de usuario"""
    ADMIN = "admin"
    USER = "user"
    VIEWER = "viewer"


class User(BaseModel):
    """Modelo de usuario"""
    id: str
    username: str
    email: EmailStr
    fullName: str
    role: UserRole = UserRole.USER
    active: bool = True
    createdAt: datetime
    
    class Config:
        use_enum_values = True


class UserCreate(BaseModel):
    """Modelo para crear usuario (sin id ni createdAt)"""
    username: str = Field(..., min_length=3, max_length=50)
    email: EmailStr
    fullName: str = Field(..., min_length=1, max_length=100)
    password: str = Field(..., min_length=6)
    role: UserRole = UserRole.USER
    active: bool = True
    
    class Config:
        use_enum_values = True


class UserUpdate(BaseModel):
    """Modelo para actualizar usuario"""
    username: Optional[str] = Field(None, min_length=3, max_length=50)
    email: Optional[EmailStr] = None
    fullName: Optional[str] = Field(None, min_length=1, max_length=100)
    role: Optional[UserRole] = None
    active: Optional[bool] = None
    
    class Config:
        use_enum_values = True


class UserResponse(BaseModel):
    """Response de usuario (sin password)"""
    id: str
    username: str
    email: EmailStr
    fullName: str
    role: UserRole
    active: bool
    createdAt: datetime
    
    class Config:
        use_enum_values = True


class LoginRequest(BaseModel):
    """Request de login"""
    username: str
    password: str


class GoogleLoginRequest(BaseModel):
    """Request de login con Google (id_token de Google Identity Services)"""
    id_token: str


class LoginResponse(BaseModel):
    """Response de login"""
    success: bool
    access_token: Optional[str] = None
    token_type: str = "bearer"
    user: Optional[UserResponse] = None
    message: Optional[str] = None


class TokenData(BaseModel):
    """Datos del token JWT"""
    username: Optional[str] = None
    user_id: Optional[str] = None
