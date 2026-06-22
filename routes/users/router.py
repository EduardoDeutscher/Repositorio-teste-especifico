import re
import bcrypt
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import select, func
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from database import get_db
from entities.user import User, utc_now

NOME_MIN_LENGTH = 3
NOME_MAX_LENGTH = 120
SENHA_MIN_LENGTH = 8

EMAIL_REGEX = re.compile(r'^[^@\s]+@[^@\s]+\.[^@\s]+$')


def validar_nome(name: str) -> str | None:
    nome_limpo = name.strip()
    if len(nome_limpo) < NOME_MIN_LENGTH:
        return f"nome muito curto; minimo de {NOME_MIN_LENGTH} caracteres"
    if len(nome_limpo) > NOME_MAX_LENGTH:
        return f"nome muito longo; maximo de {NOME_MAX_LENGTH} caracteres"
    return None


def validar_email(email: str) -> str | None:
    if not EMAIL_REGEX.match(email.strip()):
        return "email invalido; formato esperado: usuario@dominio.com"
    return None


def validar_senha(password: str) -> str | None:
    if len(password) < SENHA_MIN_LENGTH:
        return f"senha muito curta; minimo de {SENHA_MIN_LENGTH} caracteres"
    if not re.search(r"[A-Z]", password):
        return "senha precisa ter pelo menos uma letra maiuscula"
    if not re.search(r"[a-z]", password):
        return "senha precisa ter pelo menos uma letra minuscula"
    if not re.search(r"\d", password):
        return "senha precisa ter pelo menos um numero"
    return None

def hashear_senha(password: str) -> str:
    return bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")


router = APIRouter(prefix="/users", tags=["users"])


class UserCreate(BaseModel):
    name: str
    email: str
    password: str


class UserUpdate(BaseModel):
    name: str | None = None
    email: str | None = None
    password: str | None = None
    is_active: bool | None = None


def user_to_dict(user: User) -> dict:
    return {
        "id": user.id,
        "name": user.name,
        "email": user.email,
        "is_active": user.is_active,
        "created_at": str(user.created_at),
        "updated_at": str(user.updated_at),
    }


@router.post("/")
def create_user(payload: UserCreate, db: Session = Depends(get_db)):
    erro_nome = validar_nome(payload.name)
    if erro_nome:
        raise HTTPException(status_code=422, detail=erro_nome)

    erro_email = validar_email(payload.email)
    if erro_email:
        raise HTTPException(status_code=422, detail=erro_email)

    erro_senha = validar_senha(payload.password)
    if erro_senha:
        raise HTTPException(status_code=422, detail=erro_senha)

    email = payload.email.strip().lower()
    duplicated = db.scalar(select(User).where(User.email == email))
    if duplicated:
        raise HTTPException(status_code=400, detail="Esse email já esta em uso")
    user = User(
        name=payload.name.strip(),
        email=email,
        password=hashear_senha(payload.password),
    )
    db.add(user)

    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=500, detail="Erro inesperado ao salvar o usuário.")

    db.refresh(user)
    return {
        "message": "Usuário criado com sucesso.",
        "data": user_to_dict(user),
    }


@router.post("/create")
def create_user_legacy(payload: UserCreate, db: Session = Depends(get_db)):
    erro_nome = validar_nome(payload.name)
    if erro_nome:
        raise HTTPException(status_code=422, detail=erro_nome)

    erro_email = validar_email(payload.email)
    if erro_email:
        raise HTTPException(status_code=422, detail=erro_email)

    erro_senha = validar_senha(payload.password)
    if erro_senha:
        raise HTTPException(status_code=422, detail=erro_senha)

    email = payload.email.strip().lower()
    duplicated = db.scalar(select(User).where(User.email == email))
    if duplicated:
        raise HTTPException(status_code=400, detail="Esse email já esta em uso")

    user = User(name=payload.name.strip(), email=email, password=hashear_senha(payload.password))
    db.add(user)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=500, detail="Erro inesperado ao salvar o usuário.")
    db.refresh(user)
    return {"message": "Usuário legado criado sucesso.", "data": user_to_dict(user)}


@router.get("/")
def list_users(skip: int = 0, limit: int = 100, db: Session = Depends(get_db)):
    skip = max(skip, 0) # Não pode ser negativo
    limit = max(1, min(limit, 100)) # Limite mínimo de 1 e máximo de 100

    total = db.scalar(select(func.count()).select_from(User)) 
    users = db.scalars(select(User).offset(skip).limit(limit)).all()

    return {
        "message": "Lista de usuários retornada com sucesso.",
        "total": total, # Total de usuários na base, ignorando o skip e limit
        "skip": skip,
        "limit": limit,
        "data": [user_to_dict(user) for user in users],
    }


@router.get("/{user_id}")
def get_user(user_id: int, db: Session = Depends(get_db)):
    user = db.scalar(select(User).where(User.id == user_id))
    if not user:
        raise HTTPException(status_code=404, detail="Usuário não encontrado.")
    return {
        "message": "Usuário encontrado, aqui estão os dados dele.",
        "data": user_to_dict(user),
    }


@router.patch("/{user_id}")
def update_user(user_id: int, payload: UserUpdate, db: Session = Depends(get_db)):
    user = db.scalar(select(User).where(User.id == user_id))
    if user is None:
        raise HTTPException(status_code=400, detail="ID inválido; usuário não encontrado.")

    if payload.name is not None:
        erro_nome = validar_nome(payload.name)
        if erro_nome:
            raise HTTPException(status_code=422, detail=erro_nome)
        user.name = payload.name.strip()

    if payload.email is not None:
        erro_email = validar_email(payload.email)
        if erro_email:
            raise HTTPException(status_code=422, detail=erro_email)

        email = payload.email.strip().lower()
        duplicated = db.scalar(
            select(User).where(User.email == email, User.id != user_id)
        )
        if duplicated:
            raise HTTPException(status_code=400, detail="Esse email já esta em uso por outro usuário")

        user.email = email

    if payload.password is not None:
        erro_senha = validar_senha(payload.password)
        if erro_senha:
            raise HTTPException(status_code=422, detail=erro_senha)
        user.password = hashear_senha(payload.password)

    if payload.is_active is not None:
        user.is_active = payload.is_active

    user.updated_at = utc_now()
    db.commit()
    db.refresh(user)
    return {"message": "Usuário atualizado com sucesso.", "data": user_to_dict(user)}


@router.delete("/{user_id}")
def delete_user(user_id: int, db: Session = Depends(get_db)):
    user = db.scalar(select(User).where(User.id == user_id))
    if user is None:
        raise HTTPException(status_code=404, detail="Usuário não encontrado.")

    db.delete(user)
    db.commit()
    return {
        "status": "deleted",
        "id": user_id,
        "message": "Usuário excluído com sucesso.",
    }
