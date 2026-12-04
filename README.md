# Cabora App Backend

A ride-hailing backend API built with Python and FastAPI.

This project provides backend services for a taxi-booking platform. It
is designed to support customer and driver mobile applications, with
features for authentication, driver onboarding, ride management,
real-time updates, and notifications.

## Features

-   Authentication with JWT access and refresh tokens
-   Customer registration and ride history
-   Driver registration and document uploads
-   Driver approval and vehicle management
-   Ride booking, fare estimation, and cancellation
-   Driver online and offline status
-   Driver location updates and ride acceptance
-   Nearby driver matching service
-   Real-time ride events through WebSockets
-   Push notifications through Firebase Cloud Messaging
-   Customer and driver ratings
-   Administrative APIs

## Technology Stack

  Technology           Purpose
  -------------------- ------------------------------
  Python               Backend programming language
  FastAPI              API framework
  SQLAlchemy           Database ORM
  SQLite               Local development database
  Alembic              Database migrations
  Pydantic             Data validation and settings
  JWT                  Authentication
  Firebase Admin SDK   Push notifications
  WebSockets           Real-time communication
  Pytest               Testing

## Project Structure

``` text
Taxi App/
├── app/
│   ├── core/           # Security and core utilities
│   ├── models/         # Database models
│   ├── routers/        # API endpoints
│   ├── schemas/        # Request and response schemas
│   ├── services/       # Business logic and integrations
│   ├── config.py       # Application configuration
│   ├── database.py     # Database connection and sessions
│   └── main.py         # FastAPI application entry point
├── migrations/         # Alembic migration files
│   └── versions/
├── .env.example        # Example environment variables
├── alembic.ini         # Alembic configuration
├── requirements.txt    # Python dependencies
└── README.md
```

## Getting Started

### Prerequisites

-   Python installed
-   Git installed
-   A Firebase project if you want to use push notifications

### 1. Clone the repository

``` bash
git clone YOUR_REPOSITORY_URL
cd "Taxi App"
```

Replace `YOUR_REPOSITORY_URL` with the HTTPS or SSH URL of your GitHub
repository.

### 2. Create a virtual environment

``` bash
python -m venv .venv
```

On Windows PowerShell, activate it with:

``` powershell
.venv\Scripts\Activate.ps1
```

### 3. Install dependencies

``` bash
pip install -r requirements.txt
```

### 4. Configure environment variables

Create a local `.env` file from the example:

``` powershell
Copy-Item .env.example .env
```

Open `.env` and set the required values:

``` env
APP_NAME=Taxi App API
APP_ENV=development
DATABASE_URL=sqlite+aiosqlite:///./taxi_app.db
JWT_SECRET_KEY=replace_with_a_secure_secret
ACCESS_TOKEN_EXPIRE_MINUTES=30
REFRESH_TOKEN_EXPIRE_DAYS=7
```

Generate a strong, unique value for `JWT_SECRET_KEY`. Do not use the
example value in a real deployment.

### 5. Configure Firebase

Firebase is used for push notifications. The application initializes
Firebase Admin SDK using Google Application Default Credentials.

To configure it:

1.  Create a project in the Firebase Console.
2.  Enable Firebase Cloud Messaging.
3.  Create a Firebase service-account JSON key.
4.  Store the JSON file securely. Do not commit it to Git.
5.  Set the `GOOGLE_APPLICATION_CREDENTIALS` environment variable to the
    full path of the JSON file.

Example for Windows PowerShell:

``` powershell
$env:GOOGLE_APPLICATION_CREDENTIALS="F:\path\to\firebase-service-account.json"
```

Set this variable in the terminal session used to run the application.
You can also configure it in your local environment. Never publish the
service-account file or its private key.

### 6. Apply database migrations

Run:

``` bash
python -m alembic upgrade head
```

The default local database is SQLite. The database file is created
locally and is not included in the repository.

### 7. Start the development server

Run:

``` bash
python -m uvicorn app.main:app --reload
```

The API will be available at:

``` text
http://127.0.0.1:8000
```

## API Documentation

When the server is running, use these URLs:

  Resource       URL
  -------------- ------------------------------
  Swagger UI     http://127.0.0.1:8000/docs
  ReDoc          http://127.0.0.1:8000/redoc
  Health check   http://127.0.0.1:8000/health

Swagger UI can be used to explore and test the available API endpoints.

REST API routes use the `/api/v1` prefix. WebSocket routes are
registered separately.

## Database Migrations

Alembic tracks changes to the database schema.

Check the current migration:

``` bash
python -m alembic current
```

Apply all available migrations:

``` bash
python -m alembic upgrade head
```

Create a new migration after changing database models:

``` bash
python -m alembic revision --autogenerate -m "describe_the_change"
```

Review generated migration files before applying them.

## Development Status

The project is under active development.

The codebase currently includes authentication, customer and driver
management, vehicle management, ride booking, driver operations,
WebSocket communication, Firebase notification support, and ratings.

Driver matching and notification dispatch integration, end-to-end
testing, and production preparation are ongoing.

## Planned Improvements

-   Complete automated driver dispatch
-   Expand automated tests and end-to-end workflow coverage
-   Add payment gateway integration
-   Prepare PostgreSQL configuration for production
-   Improve production deployment, monitoring, and security

## Security Notes

-   Do not commit `.env` files.
-   Do not commit Firebase service-account credentials.
-   Do not commit local database files or uploaded driver documents.
-   Use strong secrets and production-specific configuration when
    deploying.

------------------------------------------------------------------------

Built with Python and FastAPI.
