#!/bin/bash

# Exit immediately if a command exits with a non-zero status
set -e

echo "Creating project structure..."

# 1. Create Directories
# Using -p to create parent directories as needed and avoid errors if they exist

# Base and API structure
mkdir -p app/api/v1/auth
mkdir -p app/api/v1/users
mkdir -p app/api/v1/courses
mkdir -p app/api/v1/lessons
mkdir -p app/api/v1/enrollments
mkdir -p app/api/v1/progress
mkdir -p app/api/v1/assessments
mkdir -p app/api/v1/public

# Core modules
mkdir -p app/core
mkdir -p app/db/migrations
mkdir -p app/models
mkdir -p app/schemas
mkdir -p app/services
mkdir -p app/repositories
mkdir -p app/tasks
mkdir -p app/utils
mkdir -p app/tests
mkdir -p app/scripts

# 2. Create Files

# Root files
touch app/main.py
touch app/alembic.ini

# API Files
touch app/api/__init__.py
touch app/api/v1/__init__.py
touch app/api/v1/router.py

# Core Files
touch app/core/__init__.py
touch app/core/config.py
touch app/core/security.py
touch app/core/dependencies.py
touch app/core/permissions.py
touch app/core/logging.py

# DB Files
touch app/db/__init__.py
touch app/db/base.py
touch app/db/session.py

# Model Files
touch app/models/__init__.py
touch app/models/user.py
touch app/models/course.py
touch app/models/lesson.py
touch app/models/enrollment.py

# Schema Files
touch app/schemas/__init__.py
touch app/schemas/auth.py
touch app/schemas/user.py
touch app/schemas/course.py
touch app/schemas/lesson.py

# Service Files
touch app/services/__init__.py
touch app/services/auth_service.py
touch app/services/user_service.py
touch app/services/course_service.py
touch app/services/progress_service.py

# Repository Files
touch app/repositories/__init__.py
touch app/repositories/user_repository.py
touch app/repositories/course_repository.py
touch app/repositories/enrollment_repository.py

# Task Files
touch app/tasks/__init__.py
touch app/tasks/email.py

# Utils Files
touch app/utils/__init__.py
touch app/utils/time.py
touch app/utils/text.py
touch app/utils/validators.py

# Test Files
touch app/tests/__init__.py
touch app/tests/conftest.py
touch app/tests/test_auth.py
touch app/tests/test_courses.py
touch app/tests/test_users.py

# Script Files
touch app/scripts/create_admin.py

echo "Project structure created successfully inside 'app/'."