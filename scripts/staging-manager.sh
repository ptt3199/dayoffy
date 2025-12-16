#!/bin/bash

# Configuration
SERVICE_NAME="dayoffy-app-staging"
REGION="ap-southeast-1"

# Colors
GREEN='\033[0;32m'
RED='\033[0;31m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

log_info() {
    echo -e "${GREEN}[INFO]${NC} $1"
}

log_error() {
    echo -e "${RED}[ERROR]${NC} $1"
}

log_warn() {
    echo -e "${YELLOW}[WARN]${NC} $1"
}

check_aws() {
    if ! command -v aws &> /dev/null; then
        log_error "AWS CLI is not installed. Please install it first."
        exit 1
    fi
}

get_service_arn() {
    aws apprunner list-services \
        --region "$REGION" \
        --query "ServiceSummaryList[?ServiceName=='$SERVICE_NAME'].ServiceArn" \
        --output text
}

get_service_status() {
    local arn=$1
    aws apprunner describe-service \
        --service-arn "$arn" \
        --region "$REGION" \
        --query "Service.Status" \
        --output text
}

wait_for_status() {
    local arn=$1
    local target_status=$2
    local timeout=600 # 10 minutes
    local interval=10
    local elapsed=0

    log_info "Waiting for service to reach status: $target_status..."

    while [ $elapsed -lt $timeout ]; do
        local status=$(get_service_status "$arn")
        
        if [ "$status" == "$target_status" ]; then
            echo # New line
            log_info "Service reached status: $target_status"
            return 0
        fi

        echo -n "."
        sleep $interval
        elapsed=$((elapsed + interval))
    done

    echo # New line
    log_error "Timeout waiting for service status: $target_status"
    return 1
}

start_service() {
    local arn=$1
    log_info "Starting service $SERVICE_NAME..."
    aws apprunner resume-service --service-arn "$arn" --region "$REGION"
    wait_for_status "$arn" "RUNNING"
}

stop_service() {
    local arn=$1
    log_info "Stopping service $SERVICE_NAME..."
    aws apprunner pause-service --service-arn "$arn" --region "$REGION"
    wait_for_status "$arn" "PAUSED"
}

restart_service() {
    local arn=$1
    local status=$(get_service_status "$arn")
    
    if [ "$status" == "PAUSED" ]; then
        log_info "Service is PAUSED. Resuming..."
        start_service "$arn"
        # start_service already waits for RUNNING
    else
        log_info "Service status is $status. Triggering new deployment to restart..."
        aws apprunner start-deployment --service-arn "$arn" --region "$REGION"
        wait_for_status "$arn" "RUNNING"
    fi
}

view_logs() {
    local arn=$1
    # Extract Service ID from ARN
    # ARN format: arn:aws:apprunner:region:account:service/name/service_id
    local service_id=$(echo "$arn" | awk -F'/' '{print $3}')
    
    if [ -z "$service_id" ]; then
        log_error "Could not extract Service ID from ARN."
        exit 1
    fi

    local log_group="/aws/apprunner/${SERVICE_NAME}/${service_id}/application"
    
    log_info "Tailing logs for group: $log_group"
    
    if command -v awslogs &> /dev/null; then
        awslogs get "$log_group" --watch --region "$REGION"
    else
        log_warn "'awslogs' is not installed. Using 'aws logs tail' (might be slower or less interactive)."
        aws logs tail "$log_group" --follow --region "$REGION" --format short
    fi
}

# Main execution
check_aws

COMMAND=$1
if [ -z "$COMMAND" ]; then
    echo "Usage: $0 {start|stop|restart|logs|status}"
    exit 1
fi

log_info "Fetching Service ARN for $SERVICE_NAME..."
SERVICE_ARN=$(get_service_arn)

if [ -z "$SERVICE_ARN" ]; then
    log_error "Service $SERVICE_NAME not found in region $REGION."
    exit 1
fi

log_info "Found ARN: $SERVICE_ARN"

case "$COMMAND" in
    start)
        start_service "$SERVICE_ARN"
        ;;
    stop)
        stop_service "$SERVICE_ARN"
        ;;
    restart)
        restart_service "$SERVICE_ARN"
        ;;
    logs)
        view_logs "$SERVICE_ARN"
        ;;
    status)
        log_info "Checking status for $SERVICE_NAME..."
        STATUS=$(get_service_status "$SERVICE_ARN")
        log_info "Current Status: $STATUS"
        ;;
    *)
        echo "Usage: $0 {start|stop|restart|logs|status}"
        exit 1
        ;;
esac
