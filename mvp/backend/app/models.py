import uuid
from datetime import UTC, datetime

from pydantic import EmailStr
from sqlmodel import Field, Relationship, SQLModel


def get_datetime_utc() -> datetime:
    return datetime.now(UTC)


# Shared properties
class UserBase(SQLModel):
    email: EmailStr = Field(unique=True, index=True, max_length=255)
    is_active: bool = True
    is_superuser: bool = False
    full_name: str | None = Field(default=None, max_length=255)


# Properties to receive via API on creation
class UserCreate(UserBase):
    password: str = Field(min_length=8, max_length=128)


class UserRegister(SQLModel):
    email: EmailStr = Field(max_length=255)
    password: str = Field(min_length=8, max_length=128)
    full_name: str | None = Field(default=None, max_length=255)


# Properties to receive via API on update, all are optional
class UserUpdate(SQLModel):
    email: EmailStr | None = Field(default=None, max_length=255)
    is_active: bool | None = None
    is_superuser: bool | None = None
    full_name: str | None = Field(default=None, max_length=255)
    password: str | None = Field(default=None, min_length=8, max_length=128)


class UserUpdateMe(SQLModel):
    full_name: str | None = Field(default=None, max_length=255)
    email: EmailStr | None = Field(default=None, max_length=255)


class UpdatePassword(SQLModel):
    current_password: str = Field(min_length=8, max_length=128)
    new_password: str = Field(min_length=8, max_length=128)


# Database model, database table inferred from class name
class User(UserBase, table=True):
    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    hashed_password: str
    auth_provider: str = Field(default="local", max_length=20)
    created_at: datetime | None = Field(default_factory=get_datetime_utc)
    items: list[Item] = Relationship(back_populates="owner", cascade_delete=True)


# Properties to return via API, id is always required
class UserPublic(UserBase):
    id: uuid.UUID
    created_at: datetime | None = None


class UsersPublic(SQLModel):
    data: list[UserPublic]
    count: int


# Shared properties
class ItemBase(SQLModel):
    title: str = Field(min_length=1, max_length=255)
    description: str | None = Field(default=None, max_length=255)


# Properties to receive on item creation
class ItemCreate(ItemBase):
    pass


# Properties to receive on item update
class ItemUpdate(SQLModel):
    title: str | None = Field(default=None, min_length=1, max_length=255)
    description: str | None = Field(default=None, max_length=255)


# Database model, database table inferred from class name
class Item(ItemBase, table=True):
    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    created_at: datetime | None = Field(default_factory=get_datetime_utc)
    owner_id: uuid.UUID = Field(
        foreign_key="user.id", nullable=False, ondelete="CASCADE"
    )
    owner: User | None = Relationship(back_populates="items")


# Properties to return via API, id is always required
class ItemPublic(ItemBase):
    id: uuid.UUID
    owner_id: uuid.UUID
    created_at: datetime | None = None


class ItemsPublic(SQLModel):
    data: list[ItemPublic]
    count: int


# Generic message
class Message(SQLModel):
    message: str


# JSON payload containing access token
class Token(SQLModel):
    access_token: str
    token_type: str = "bearer"


# Contents of JWT token
class TokenPayload(SQLModel):
    sub: str | None = None


class NewPassword(SQLModel):
    token: str
    new_password: str = Field(min_length=8, max_length=128)


# Visa workflow records. Every child is scoped through its application owner.
class VisaApplication(SQLModel, table=True):
    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    owner_id: uuid.UUID = Field(
        foreign_key="user.id", nullable=False, ondelete="CASCADE", index=True
    )
    destination: str = Field(default="GB", max_length=2)
    title: str = Field(default="英国签证准备", max_length=255)
    status: str = Field(default="draft", max_length=32)
    input_version: int = Field(default=1, nullable=False)
    created_at: datetime = Field(default_factory=get_datetime_utc, nullable=False)
    updated_at: datetime = Field(default_factory=get_datetime_utc, nullable=False)


class VisaMessage(SQLModel, table=True):
    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    application_id: uuid.UUID = Field(
        foreign_key="visaapplication.id", nullable=False, ondelete="CASCADE", index=True
    )
    role: str = Field(default="user", max_length=16)
    content: str = Field(min_length=1, max_length=10000)
    created_at: datetime = Field(default_factory=get_datetime_utc, nullable=False)


class VisaChatReply(SQLModel, table=True):
    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    user_message_id: uuid.UUID = Field(
        foreign_key="visamessage.id", ondelete="CASCADE", nullable=False, unique=True
    )
    assistant_message_id: uuid.UUID = Field(
        foreign_key="visamessage.id", ondelete="CASCADE", nullable=False, unique=True
    )
    created_at: datetime = Field(default_factory=get_datetime_utc, nullable=False)


class VisaFact(SQLModel, table=True):
    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    application_id: uuid.UUID = Field(
        foreign_key="visaapplication.id", nullable=False, ondelete="CASCADE", index=True
    )
    key: str = Field(min_length=1, max_length=100)
    value: str = Field(min_length=1, max_length=2000)
    source_type: str = Field(default="user_statement", max_length=32)
    source_ref: str | None = Field(default=None, max_length=500)
    supersedes_id: uuid.UUID | None = Field(default=None, foreign_key="visafact.id")
    created_at: datetime = Field(default_factory=get_datetime_utc, nullable=False)


class VisaIssue(SQLModel, table=True):
    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    application_id: uuid.UUID = Field(
        foreign_key="visaapplication.id", nullable=False, ondelete="CASCADE", index=True
    )
    category: str = Field(max_length=20)
    title: str = Field(min_length=1, max_length=500)
    description: str = Field(default="", max_length=5000)
    evidence_ref: str | None = Field(default=None, max_length=500)
    rule_key: str | None = Field(default=None, max_length=100)
    status: str = Field(default="open", max_length=32)
    created_at: datetime = Field(default_factory=get_datetime_utc, nullable=False)
    updated_at: datetime = Field(default_factory=get_datetime_utc, nullable=False)


class VisaClarification(SQLModel, table=True):
    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    issue_id: uuid.UUID = Field(
        foreign_key="visaissue.id", nullable=False, ondelete="CASCADE", index=True
    )
    content: str = Field(min_length=1, max_length=10000)
    created_at: datetime = Field(default_factory=get_datetime_utc, nullable=False)


class VisaIssueDocument(SQLModel, table=True):
    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    issue_id: uuid.UUID = Field(
        foreign_key="visaissue.id", nullable=False, ondelete="CASCADE", index=True
    )
    document_id: uuid.UUID = Field(
        foreign_key="visadocument.id", nullable=False, ondelete="CASCADE", index=True
    )
    created_at: datetime = Field(default_factory=get_datetime_utc, nullable=False)


class VisaDocument(SQLModel, table=True):
    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    application_id: uuid.UUID = Field(
        foreign_key="visaapplication.id", nullable=False, ondelete="CASCADE", index=True
    )
    filename: str = Field(max_length=255)
    media_type: str = Field(max_length=32)
    sha256: str = Field(max_length=64)
    size_bytes: int
    storage_key: str = Field(max_length=64)
    storage_backend: str = Field(default="local", max_length=20)
    category: str = Field(default="未分类", max_length=30)
    subject: str = Field(default="待确认", max_length=20)
    supersedes_document_id: uuid.UUID | None = Field(
        default=None, foreign_key="visadocument.id"
    )
    is_current: bool = Field(default=True, nullable=False)
    parse_status: str = Field(default="not_processed", max_length=32)
    created_at: datetime = Field(default_factory=get_datetime_utc, nullable=False)


class VisaExportSnapshot(SQLModel, table=True):
    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    application_id: uuid.UUID = Field(
        foreign_key="visaapplication.id", nullable=False, ondelete="CASCADE", index=True
    )
    input_version: int
    manifest_json: str
    storage_key: str = Field(max_length=64)
    created_at: datetime = Field(default_factory=get_datetime_utc, nullable=False)


class VisaParseJob(SQLModel, table=True):
    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    document_id: uuid.UUID = Field(
        foreign_key="visadocument.id", nullable=False, ondelete="CASCADE", index=True
    )
    status: str = Field(default="queued", max_length=32)
    remote_task_id: str | None = Field(default=None, max_length=255)
    result_json: str | None = None
    error_code: str | None = Field(default=None, max_length=100)
    created_at: datetime = Field(default_factory=get_datetime_utc, nullable=False)
    updated_at: datetime = Field(default_factory=get_datetime_utc, nullable=False)


class VisaReviewRun(SQLModel, table=True):
    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    application_id: uuid.UUID = Field(
        foreign_key="visaapplication.id", nullable=False, ondelete="CASCADE", index=True
    )
    input_version: int
    rules_version: str = Field(max_length=50)
    scope: str = Field(max_length=255)
    metrics_json: str | None = None
    created_at: datetime = Field(default_factory=get_datetime_utc, nullable=False)


class VisaIssueEvent(SQLModel, table=True):
    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    issue_id: uuid.UUID = Field(
        foreign_key="visaissue.id", nullable=False, ondelete="CASCADE", index=True
    )
    actor_type: str = Field(max_length=20)
    action: str = Field(max_length=50)
    previous_status: str | None = Field(default=None, max_length=32)
    new_status: str = Field(max_length=32)
    reason: str | None = Field(default=None, max_length=500)
    created_at: datetime = Field(default_factory=get_datetime_utc, nullable=False)
