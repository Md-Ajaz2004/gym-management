"""
WSGI entry point for PythonAnywhere deployment.
Point PythonAnywhere's Web -> WSGI configuration file to this module.
"""

from app import app as application
