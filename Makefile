.PHONY: clean kill run run2 all compose
.IGNORE: kill

# Makefile for building and pushing a Docker image
# Variables
include .env

all:
run:
	nohup ./env/bin/gunicorn main:app --workers 1 --worker-class uvicorn.workers.UvicornWorker --bind 127.0.0.1:8299 --reload &

run2:
	nohup ./env/bin/gunicorn main:app --workers 1 --worker-class uvicorn.workers.UvicornWorker --bind 127.0.0.1:8299 --reload >/dev/null 2>&1 &

# Docker compose

compose:
	docker-compose -f docker-compose.yml --env-file .env up -d --build

down:
	docker-compose -f docker-compose.yml --env-file .env up -d --build


# DB migration

dbinit:
	alembic init alembic

dbrevision:
	alembic revision --autogenerate -m "update"

dbupgrade:
	alembic upgrade head

dbdowngrade:
	alembic downgrade head


kill:
	pkill -f "127.0.0.1:8299"

clean:
	@echo "clean is None"
