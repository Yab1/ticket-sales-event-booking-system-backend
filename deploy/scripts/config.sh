#!/bin/bash

export PROJECT_NAME="ticket_sales_event_booking_system_backend"
export IMAGE_NAME="ticket_sales_event_booking_system_backend:latest"
export COMPOSE_FILE="deploy/docker-compose.yml"

export JENKINS_ENV_FILE="/var/lib/jenkins/api/ticket-sales-event-booking-system-backend/ticket_sales_event_booking_system_backend.env"
export JENKINS_SECRETS_FILE="/var/lib/jenkins/api/ticket-sales-event-booking-system-backend/secrets.yml"
export JENKINS_WORKSPACE_PATTERN="ticket-sales-event-booking-system-backend"
