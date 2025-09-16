#!/bin/bash

echo "Before restarting uvicorn:"
tasklist | grep uvicorn

# Kill old uvicorn processes (if any)
taskkill //F //IM uvicorn.exe 2>nul