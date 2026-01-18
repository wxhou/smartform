#!/bin/bash

if [ ! -d "logs" ]; then
  mkdir logs
  echo "Initializing logs directory!"
else
  echo "logs directory already exists"
fi

if [ ! -d "upload" ]; then
  mkdir upload
  echo "Initializing upload directory!"
else
  echo "upload directory already exists"
fi

echo "Starting SmartForm application..."

# Use exec so gunicorn becomes PID 1 and receives signals from Docker
exec gunicorn main:app --workers 1 --worker-class uvicorn.workers.UvicornWorker --bind 0.0.0.0:8299