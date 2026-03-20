# Contributing to MediCore

Thank you for your interest in contributing. Here is how to get started.

## Setup

1. Fork the repository on GitHub
2. Clone your fork

       git clone https://github.com/yourusername/medicore.git
       cd medicore

3. Create a virtual environment

       python3 -m venv .venv
       source .venv/bin/activate
       pip install -r requirements.txt

4. Copy the environment file

       cp .env.example .env

   Fill in your values. Set MOCK_TRIAGE=true to develop without API credits.

5. Start PostgreSQL

       docker-compose up db -d

6. Run the server

       python3 run.py

## Running Tests

       MOCK_TRIAGE=true python3 -m pytest tests/ -v

All tests must pass before submitting a pull request.

## Guidelines

- Write tests for every new feature
- Follow the existing code style — run Black before committing

       black app/ tests/

- Keep routes thin — business logic belongs in app/services/
- One feature per pull request
- Update the README if you add or change an endpoint

## Reporting Issues

Open an issue on GitHub with:
- A clear description of the problem
- Steps to reproduce
- Expected vs actual behaviour
- Your Python version and OS

## Feature Requests

Open an issue with the feature request label. Describe the use case and
why it would be valuable to other developers.