const MAX_RETRY_COUNT = 2

function nextTemporaryFailure(value) {
  const current = Math.max(0, Math.min(MAX_RETRY_COUNT, Math.floor(Number(value) || 0)))
  const retryCount = Math.min(MAX_RETRY_COUNT, current + 1)
  return { retryCount, shouldRetry: current < MAX_RETRY_COUNT }
}

function resetRetryCount() {
  return 0
}

module.exports = { MAX_RETRY_COUNT, nextTemporaryFailure, resetRetryCount }
