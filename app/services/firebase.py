
from pathlib import Path

import firebase_admin
from firebase_admin import credentials


def initialize_firebase():
    """
    Initialize Firebase Admin SDK once using
    the project's service account credentials.
    """

    if firebase_admin._apps:
        return

    project_root = Path(__file__).resolve().parents[2]

    service_account_path = (
        project_root
        / "secrets"
        / "firebase-service-account.json"
    )

    if not service_account_path.is_file():
        raise FileNotFoundError(
            f"Firebase service account file not found: "
            f"{service_account_path}"
        )

    credential = credentials.Certificate(
        str(service_account_path)
    )

    if not credential.project_id:
        raise ValueError(
            "Firebase project ID is missing from the service account."
        )

    firebase_admin.initialize_app(
        credential,
        options={
            "projectId": credential.project_id,
        },
    )

    print("Firebase Admin SDK initialized successfully.")
