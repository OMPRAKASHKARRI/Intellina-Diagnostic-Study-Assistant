from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

import auth
from database import get_db
from models import User
from schemas import LoginIn, ProfileUpdate, RegisterIn

router = APIRouter(prefix="/api/auth", tags=["auth"])


def user_out(u: User) -> dict:
    return {"id": u.id, "name": u.name, "email": u.email, "created_at": u.created_at.isoformat() if u.created_at else None}


@router.post("/register", status_code=201)
def register(body: RegisterIn, db: Session = Depends(get_db)):
    email = body.email.lower()
    if db.query(User).filter(User.email == email).first():
        raise HTTPException(409, "An account with this email already exists")
    user = User(email=email, name=body.name.strip(), hashed_password=auth.hash_password(body.password))
    db.add(user); db.commit(); db.refresh(user)
    return {"access_token": auth.create_access_token(user.id), "token_type": "bearer", "user": user_out(user)}


@router.post("/login")
def login(body: LoginIn, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.email == body.email.lower().strip()).first()
    if not user or not auth.verify_password(body.password, user.hashed_password):
        raise HTTPException(401, "Incorrect email or password")
    return {"access_token": auth.create_access_token(user.id), "token_type": "bearer", "user": user_out(user)}


@router.get("/me")
def me(user: User = Depends(auth.get_current_user)):
    return user_out(user)


@router.patch("/me")
def update_me(body: ProfileUpdate, user: User = Depends(auth.get_current_user), db: Session = Depends(get_db)):
    if body.name:
        user.name = body.name.strip()
    if body.new_password:
        if not body.current_password or not auth.verify_password(body.current_password, user.hashed_password):
            raise HTTPException(400, "Current password is incorrect")
        user.hashed_password = auth.hash_password(body.new_password)
    db.commit(); db.refresh(user)
    return user_out(user)
