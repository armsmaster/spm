"""Shared platform code for SPM microservices (structured products monitor).

Kept intentionally small: things every service needs in exactly the same way
(token verification, JSON logging, DB session, audit records, task queue).
Business logic never lives here.
"""
