 Taxi App Backend



A ride-hailing backend API built with \*\*FastAPI\*\*, \*\*SQLAlchemy\*\*, and \*\*Firebase\*\*, designed to power customer and driver applications.



The project provides the core backend infrastructure for a taxi-booking platform, including authentication, driver onboarding, ride management, fare estimation, real-time tracking, and push notifications.



\## Features



\- \*\*Authentication \& Authorization\*\* – JWT-based authentication, access and refresh tokens, and role-based access.

\- \*\*Customer Management\*\* – Customer registration, login, and ride history.

\- \*\*Driver Management\*\* – Driver registration, document uploads, approval workflows, and vehicle management.

\- \*\*Ride Management\*\* – Ride booking, fare estimation, cancellation, and ride lifecycle management.

\- \*\*Driver Operations\*\* – Online/offline status, location updates, ride discovery, and ride acceptance.

\- \*\*Driver Matching\*\* – Nearby eligible driver discovery based on location and vehicle category.

\- \*\*Real-Time Tracking\*\* – WebSocket-based ride updates.

\- \*\*Push Notifications\*\* – Firebase Cloud Messaging integration.

\- \*\*Ratings \& Reviews\*\* – Customer and driver rating functionality.

\- \*\*Admin APIs\*\* – Driver approvals, document management, and administrative operations.



\## Tech Stack



| Technology | Purpose |

|---|---|

| Python | Backend programming |

| FastAPI | REST API framework |

| SQLAlchemy | ORM and database operations |

| SQLite | Local development database |

| Alembic | Database migrations |

| Pydantic | Data validation and settings |

| JWT | Authentication |

| Firebase Admin SDK | Push notifications |

| WebSockets | Real-time communication |

| Pytest | Testing |



\## Project Structure



```text

Taxi App/

│

├── app/

│   ├── core/

│   │   └── security.py

│   │

│   ├── models/

│   ├── routers/

│   ├── schemas/

│   ├── services/

│   │

│   ├── config.py

│   ├── database.py

│   └── main.py

│

├── migrations/

│   └── versions/

│

├── requirements.txt

├── alembic.ini

├── .env.example

├── .gitignore

└── README.md

```



\## Getting Started



\### 1. Clone the repository



```bash

git clone YOUR\_GITHUB\_REPOSITORY\_URL

cd "Taxi App"

```



\### 2. Create a virtual environment



```bash

python -m venv .venv

```



Activate it on Windows:



```powershell

.venv\\Scripts\\Activate.ps1

```



\### 3. Install dependencies



```bash

pip install -r requirements.txt

```



\### 4. Configure environment variables



Create a `.env` file in the project root.



```env

APP\_NAME=Taxi App API

APP\_ENV=development

DATABASE\_URL=sqlite+aiosqlite:///./taxi\_app.db

JWT\_SECRET\_KEY=your\_secure\_secret\_key

ACCESS\_TOKEN\_EXPIRE\_MINUTES=30

REFRESH\_TOKEN\_EXPIRE\_DAYS=7

```



Never commit `.env` or private credentials to GitHub.



\### 5. Configure Firebase



1\. Create a Firebase project.

2\. Generate a Firebase Admin SDK service-account credential.

3\. Store the JSON file securely inside the local `secrets/` directory.

4\. Configure the credential path according to the Firebase initialization service.



Never upload Firebase service-account credentials to the repository.



\### 6. Run database migrations



```bash

python -m alembic upgrade head

```



\### 7. Start the development server



```bash

python -m uvicorn app.main:app --reload

```



The API will be available at:



```text

http://127.0.0.1:8000

```



\## API Documentation



FastAPI automatically generates interactive API documentation.



\- \*\*Swagger UI:\*\* http://127.0.0.1:8000/docs

\- \*\*ReDoc:\*\* http://127.0.0.1:8000/redoc

\- \*\*Health Check:\*\* http://127.0.0.1:8000/health



\## API Versioning



REST API endpoints use the `/api/v1` prefix.



WebSocket endpoints are registered separately.



\## Database Migrations



Create a new migration:



```bash

python -m alembic revision --autogenerate -m "migration\_description"

```



Apply migrations:



```bash

python -m alembic upgrade head

```



Check the current migration:



```bash

python -m alembic current

```



\## Development Status



The backend is under active development.



Core authentication, driver management, ride booking, driver operations, WebSocket communication, notifications, and ratings functionality have been implemented.



Driver matching and notification dispatch integration, comprehensive testing, and production deployment are ongoing.



\## Future Improvements



\- PostgreSQL production database integration

\- Automated driver dispatch and matching

\- End-to-end testing

\- Payment gateway integration

\- Production deployment and monitoring

\- Enhanced security and scalability



\---



\*Powering smarter rides, from booking to destination.\*

