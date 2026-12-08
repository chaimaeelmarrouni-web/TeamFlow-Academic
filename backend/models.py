"""Schémas Pydantic : ils vérifient les données entrantes avant le SQL."""
from datetime import date
from typing import Literal
from pydantic import BaseModel, Field, field_validator

Category = Literal['Course','Homework','Exam','Internship','Personal','Project']
Priority = Literal['Low','Medium','High']
Status = Literal['To Do','In Progress','Done']

class RegisterInput(BaseModel):
    """Données minimales pour créer un compte étudiant."""
    full_name: str = Field(min_length=1, max_length=100)
    email: str = Field(min_length=5, max_length=254)
    password: str = Field(min_length=10, max_length=128)

    @field_validator('email')
    @classmethod
    def validate_email(cls, value: str) -> str:
        """Vérifie une adresse au format simple sans bibliothèque externe."""
        if value.count('@') != 1 or '.' not in value.rsplit('@', 1)[1]:
            raise ValueError('Adresse email invalide')
        return value.strip().lower()

class LoginInput(BaseModel):
    """Identifiants présentés au formulaire de connexion."""
    email: str = Field(min_length=5, max_length=254)
    password: str

    @field_validator('email')
    @classmethod
    def validate_email(cls, value: str) -> str:
        """Refuse les identifiants dont la forme ne ressemble pas à un email."""
        if value.count('@') != 1 or '.' not in value.rsplit('@', 1)[1]:
            raise ValueError('Adresse email invalide')
        return value.strip().lower()

class TaskInput(BaseModel):
    """Champs modifiables d'une tâche; aucun owner_id n'est accepté."""
    title: str = Field(min_length=1, max_length=160)
    description: str = Field(default='', max_length=3000)
    category: Category = 'Course'
    priority: Priority = 'Medium'
    status: Status = 'To Do'
    deadline: date | None = None
    project_id: int | None = None

class ProjectInput(BaseModel):
    """Champs modifiables d'un projet académique."""
    name: str = Field(min_length=1, max_length=160)
    description: str = Field(default='', max_length=3000)
    start_date: date | None = None
    deadline: date | None = None
    status: Status = 'In Progress'

class JoinProjectInput(BaseModel):
    """Code à usage d'invitation fourni par une personne déjà authentifiée."""
    invitation_code: str = Field(min_length=12, max_length=100)

class SharedTaskInput(BaseModel):
    """Informations d'une tâche visible par les membres d'un projet."""
    title: str = Field(min_length=1, max_length=160)
    description: str = Field(default='', max_length=3000)
    assigned_user_id: int | None = None
    priority: Literal['Low','Medium','High','Urgent'] = 'Medium'
    status: Literal['To Do','In Progress','Review','Done'] = 'To Do'
    deadline: date | None = None

class SharedTaskStatusInput(BaseModel):
    """Changement de statut accessible au membre responsable de la tâche."""
    status: Literal['To Do','In Progress','Review','Done']
