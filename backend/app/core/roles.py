import enum


class Role(str, enum.Enum):
    SUPER_ADMIN = "super_admin"
    TENANT_ADMIN = "tenant_admin"
    TEACHER = "teacher"
    NURSE = "nurse"
    PARENT = "parent"
