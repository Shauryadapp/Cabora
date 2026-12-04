
import firebase_admin
from firebase_admin import credentials


def initialize_firebase():
    """
    Initialize Firebase Admin SDK once.
    Credentials are loaded from the
    GOOGLE_APPLICATION_CREDENTIALS environment variable.
    """

    if not firebase_admin._apps:
        credential = credentials.ApplicationDefault()

        firebase_admin.initialize_app(credential)

        print("Firebase Admin SDK initialized successfully.")
