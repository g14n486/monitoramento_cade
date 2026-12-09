"""Failures a collection run records and survives (anything else aborts the run)."""

import sqlite3
from http.client import HTTPException

from cade_core.exceptions import CadeError

RECOVERABLE_ERRORS = (CadeError, OSError, ValueError, HTTPException, sqlite3.Error)
