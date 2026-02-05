"""Add local authentication fields to users table.

Revision ID: 002
Revises: 001
Create Date: 2024-01-02 00:00:01.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '002'
down_revision: Union[str, None] = '001'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Create auth_provider enum
    auth_provider_enum = sa.Enum('LOCAL', 'GOOGLE', name='authprovider')
    auth_provider_enum.create(op.get_bind(), checkfirst=True)

    # Add new columns for local authentication
    op.add_column('users', sa.Column('hashed_password', sa.String(length=255), nullable=True))
    op.add_column('users', sa.Column('auth_provider', auth_provider_enum, nullable=True))
    op.add_column('users', sa.Column('is_active', sa.Boolean(), nullable=True))
    op.add_column('users', sa.Column('email_verified', sa.Boolean(), nullable=True))

    # Set default values for existing users (Google auth users)
    op.execute("UPDATE users SET auth_provider = 'GOOGLE' WHERE auth_provider IS NULL")
    op.execute("UPDATE users SET is_active = TRUE WHERE is_active IS NULL")
    op.execute("UPDATE users SET email_verified = TRUE WHERE email_verified IS NULL")

    # Make columns NOT NULL after setting defaults
    op.alter_column('users', 'auth_provider', nullable=False)
    op.alter_column('users', 'is_active', nullable=False)
    op.alter_column('users', 'email_verified', nullable=False)

    # Make google_id nullable (for local auth users)
    op.alter_column('users', 'google_id', existing_type=sa.String(length=255), nullable=True)


def downgrade() -> None:
    # Make google_id NOT NULL again (will fail if there are local-only users)
    op.alter_column('users', 'google_id', existing_type=sa.String(length=255), nullable=False)

    # Drop new columns
    op.drop_column('users', 'email_verified')
    op.drop_column('users', 'is_active')
    op.drop_column('users', 'auth_provider')
    op.drop_column('users', 'hashed_password')

    # Drop auth_provider enum
    op.execute('DROP TYPE IF EXISTS authprovider')
