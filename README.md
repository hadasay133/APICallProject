# APICallProject

**API Automation Testing | Python | Pytest | REST API**

An automated API testing project built with Python and Pytest, designed to validate a Call Management API, including synchronous and asynchronous operations.

## Features

- API Objects architecture.
- HTTP client with timeout handling.
- Asynchronous status polling.
- Local mock server for independent testing.
- Duplicate request and idempotency validation.
- Positive and negative API testing.

## Project Structure

```text
APICallProject/
├── api_objects/
│   ├── calls_api.py
│   ├── models.py
│   ├── transport.py
│   ├── async_poller.py
│   └── mock_server.py
├── tests/
│   └── test_calls_api.py
└── README.md
```

## API Endpoints

| Method | Endpoint | Description |
|---|---|---|
| POST | `/api/v1/calls` | Create a call |
| GET | `/api/v1/calls/{id}` | Retrieve call details |
| POST | `/api/v1/calls/{id}/events` | Submit call events |

## Test Coverage

- Successful call creation and completion.
- Duplicate external ID validation (`409`).
- Invalid duration validation (`400`).
- Non-existent call validation (`404`).
- Duplicate event handling (Idempotency).
- HTTP timeout handling.
- Asynchronous call status transitions.

## Installation

```bash
pip install pytest requests
```

## Run Tests

```bash
python -m pytest -v
```

## Technologies

- Python
- Pytest
- Requests
- Dataclasses
- Threading / Lock
