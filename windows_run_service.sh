#!/bin/bash

echo "Before restarting uvicorn:"
tasklist | grep uvicorn

# Kill old uvicorn processes (if any)
taskkill //F //IM uvicorn.exe 2>nul

# Start FastAPI app with uvicorn
# uvicorn main:app --host 0.0.0.0 --port 6000 --log-level info --access-log &
uvicorn main:app --host 0.0.0.0 --port 6000 --log-level info --access-log &


echo "After restarting uvicorn:"
tasklist | grep uvicorn
