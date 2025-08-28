#!/usr/bin/env python3
"""
WSGI entry point for production deployment.
This file is used by application servers like Gunicorn.
"""

from app import create_app

# Create application instance
application = create_app()

if __name__ == "__main__":
    application.run()