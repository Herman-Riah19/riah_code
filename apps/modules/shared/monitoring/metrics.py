"""Prometheus metrics exposed by the Riah Code application."""

from prometheus_client import Counter, Gauge, Histogram


HTTP_REQUESTS_TOTAL = Counter(
    "http_requests_total",
    "Total HTTP requests",
    ["method", "endpoint", "status"],
)
HTTP_REQUEST_DURATION = Histogram(
    "http_request_duration_seconds",
    "HTTP request latency",
    ["method", "endpoint"],
)
JOB_STARTED = Counter("jobs_started_total", "Jobs started", ["type"])
JOB_COMPLETED = Counter(
    "jobs_completed_total",
    "Jobs completed",
    ["type", "status"],
)
JOB_DURATION = Histogram("job_duration_seconds", "Job duration", ["type"])
TRAINING_STEP = Counter("training_step_total", "Training steps completed")
TRAINING_LOSS = Gauge("training_loss", "Current training loss")
TRAINING_LR = Gauge("training_learning_rate", "Current learning rate")
TRAINING_TOKENS_PER_SEC = Gauge(
    "training_tokens_per_sec",
    "Training throughput",
)
GPU_MEMORY_USED = Gauge(
    "gpu_memory_used_bytes",
    "GPU memory used",
    ["device"],
)
GPU_UTILIZATION = Gauge(
    "gpu_utilization_percent",
    "GPU utilization",
    ["device"],
)
INFERENCE_REQUESTS = Counter(
    "inference_requests_total",
    "Inference requests",
    ["model", "status"],
)
INFERENCE_LATENCY = Histogram(
    "inference_latency_seconds",
    "Inference latency",
    ["model"],
)
INFERENCE_TOKENS_PER_SEC = Gauge(
    "inference_tokens_per_sec",
    "Generation throughput",
    ["model"],
)
MODEL_LOADED = Gauge(
    "model_loaded",
    "Model currently loaded",
    ["checkpoint_id"],
)
CHAT_SESSIONS_ACTIVE = Gauge(
    "chat_sessions_active",
    "Active chat sessions",
)
CHAT_MESSAGES_TOTAL = Counter(
    "chat_messages_total",
    "Messages sent",
    ["role"],
)
WS_CONNECTIONS = Gauge(
    "websocket_connections_active",
    "Active WebSocket connections",
)
