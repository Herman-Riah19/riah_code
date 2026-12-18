const NUMBER_FORMATTER = new Intl.NumberFormat('fr-FR')
const DATE_FORMATTER = new Intl.DateTimeFormat('fr-FR', {
  dateStyle: 'medium',
  timeStyle: 'short',
})

const BYTE_UNITS = ['o', 'Ko', 'Mo', 'Go', 'To'] as const

export function formatNumber(value: number): string {
  if (!Number.isFinite(value)) return '0'
  if (value !== 0 && Math.abs(value) < 0.001) return value.toExponential(2)
  return NUMBER_FORMATTER.format(value)
}

/** Formatage compact pour les grands nombres (1.2k, 3.4M, 5.6B). */
export function formatCompactNumber(value: number | null | undefined): string {
  if (value === null || value === undefined || !Number.isFinite(value)) return 'N/A'
  const abs = Math.abs(value)
  const sign = value < 0 ? '-' : ''
  if (abs >= 1e9) return `${sign}${(abs / 1e9).toFixed(1)}B`
  if (abs >= 1e6) return `${sign}${(abs / 1e6).toFixed(1)}M`
  if (abs >= 1e3) return `${sign}${(abs / 1e3).toFixed(1)}k`
  return NUMBER_FORMATTER.format(value)
}

export function formatBytes(bytes: number): string {
  if (!Number.isFinite(bytes) || bytes <= 0) return `0 ${BYTE_UNITS[0]}`
  const exponent = Math.min(
    Math.floor(Math.log(bytes) / Math.log(1024)),
    BYTE_UNITS.length - 1,
  )
  const size = bytes / 1024 ** exponent
  const digits = exponent === 0 ? 0 : 1
  return `${size.toFixed(digits)} ${BYTE_UNITS[exponent]}`
}

export function formatDate(value: string): string {
  const date = new Date(value)
  if (Number.isNaN(date.getTime())) return '-'
  return DATE_FORMATTER.format(date)
}

/** Duree lisible a partir d'un nombre de secondes (s, min, h, j). */
export function formatDuration(seconds: number | null | undefined): string {
  if (seconds === null || seconds === undefined || !Number.isFinite(seconds) || seconds < 0) {
    return 'N/A'
  }
  if (seconds < 60) return `${seconds.toFixed(0)}s`
  if (seconds < 3600) return `${(seconds / 60).toFixed(1)}min`
  if (seconds < 86400) return `${(seconds / 3600).toFixed(1)}h`
  return `${(seconds / 86400).toFixed(1)}j`
}

/** Perplexite explicite ou derivee de la loss via exp(loss). */
export function formatPerplexity(
  perplexity: number | null | undefined,
  loss: number | null | undefined,
): string {
  if (perplexity !== null && perplexity !== undefined && Number.isFinite(perplexity)) {
    return perplexity.toFixed(2)
  }
  if (loss !== null && loss !== undefined && Number.isFinite(loss)) {
    return Math.exp(loss).toFixed(2)
  }
  return 'N/A'
}

export function formatTokensPerStep(batchSize: number, seqLen: number): string {
  const tokens = batchSize * seqLen
  return tokens >= 1e6
    ? `${(tokens / 1e6).toFixed(1)}M`
    : tokens >= 1e3
      ? `${(tokens / 1e3).toFixed(0)}k`
      : String(tokens)
}

/**
 * Tokens effectifs par step en tenant compte de l'accumulation de gradient.
 * Retourne `N/A` si les dimensions sont absentes (config archivee).
 */
export function formatEffectiveTokensPerStep(
  batchSize?: number | null,
  seqLen?: number | null,
  gradientAccumulationSteps?: number | null,
): string {
  if (!batchSize || !seqLen) return 'N/A'
  return formatCompactNumber(batchSize * seqLen * (gradientAccumulationSteps ?? 1))
}

export function formatTotalTokens(batchSize: number, seqLen: number, maxSteps: number): string {
  const total = batchSize * seqLen * maxSteps
  if (total >= 1e9) return `${(total / 1e9).toFixed(2)}B`
  if (total >= 1e6) return `${(total / 1e6).toFixed(1)}M`
  if (total >= 1e3) return `${(total / 1e3).toFixed(1)}k`
  return String(total)
}

export function formatBillionProgress(batchSize: number, seqLen: number, maxSteps: number): string {
  const total = batchSize * seqLen * maxSteps
  const pct = (total / 1e9) * 100
  return `${pct.toFixed(1)}%`
}
