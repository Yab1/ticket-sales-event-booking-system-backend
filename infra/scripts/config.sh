#!/bin/bash

export PROJECT_NAME="ticket_sales_event_booking_system_backend_infra"
export COMPOSE_DIR="infra"

# Host-side env for compose (ports, passwords). Keep next to app env on the agent.
export JENKINS_ENV_FILE="/var/lib/jenkins/api/ticket-sales-event-booking-system-backend/ticket_sales_event_booking_system_backend_infra.env"
export JENKINS_WORKSPACE_PATTERN="ticket-sales-event-booking-system-backend"
