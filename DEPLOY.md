# Deployment Instructions

## Clone & Setup

```bash
# Clone the repository
git clone <repo-url>
cd Alcovia

# Install dependencies
pip install -r requirements.txt

# Run tests
pytest -v

# Start the service
uvicorn app.main:app --port 8000
```

## One-Liner

```bash
pip install -r requirements.txt && uvicorn app.main:app --port 8000
```

## Using Make

```bash
# Install
make install

# Run (with auto-reload)
make run

# Test
make test

# Clean
make clean
```

## Service Endpoints

```bash
# Get all tools
curl http://localhost:8000/tools

# Example: List students
curl -X POST http://localhost:8000/tools/list_students \
  -H "Content-Type: application/json" \
  -d '{
    "caller_id": "P001",
    "role": "parent",
    "args": {}
  }'

# Example: Get roadmap
curl -X POST http://localhost:8000/tools/get_roadmap \
  -H "Content-Type: application/json" \
  -d '{
    "caller_id": "ST001",
    "role": "teen",
    "args": {"student_id": "ST001"}
  }'

# Reset data
curl -X POST http://localhost:8000/reset
```

## Testing

```bash
# Run all tests
pytest -v

# Run specific test file
pytest tests/test_authorization.py -v

# Run with coverage
pytest --cov=app tests/

# Quick smoke test
python verify_build.py
```

## Project Structure

```
.
├── app/                    # Service code
│   ├── main.py            # FastAPI app
│   ├── clock.py           # Time management
│   ├── data_store.py      # Data loading/reset
│   ├── errors.py          # Error definitions
│   ├── policy.py          # Authorization rules
│   ├── normalize.py       # Data normalization
│   └── tools/             # Tool implementations (8 tools)
├── tests/                 # Test suite (81 tests)
├── data/                  # Synthetic data
├── scripts/               # Audit and verification scripts
├── requirements.txt       # Dependencies
├── Makefile              # Convenience commands
├── README.md             # Main documentation
└── verify_build.py       # Quick verification
```

## Troubleshooting

### "Port 8000 already in use"
```bash
uvicorn app.main:app --port 8001
```

### Import errors
```bash
# Make sure you're in the repo root
cd /path/to/Alcovia

# Reinstall
pip install -r requirements.txt --force-reinstall
```

### Test failures
```bash
# Reset everything
make clean

# Reinstall and test
pip install -r requirements.txt
pytest -v
```

## Environment Variables

```bash
# Custom action log path (default: ./actions_log.jsonl)
export ACTIONS_LOG_PATH=/path/to/log
uvicorn app.main:app --port 8000
```

## Notes

- The service uses in-memory data storage
- Data is loaded from `data/` directory on startup
- Reset via POST /reset restores pristine state
- Action log is append-only JSON lines
- No external database needed
- Single-threaded (safe for testing)

---

For more details, see README.md and SUBMISSION_SUMMARY.md
