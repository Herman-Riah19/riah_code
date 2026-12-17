import { useCallback, useEffect, useState } from 'react'
import { modelExportApi } from '@/services/modelExportApi'
import type {
  ModelExportPayload,
  ModelExportRecord,
  ModelImportPayload,
  ModelImportResult,
} from '@/types/evaluation'

function toMessage(cause: unknown): string {
  return cause instanceof Error ? cause.message : 'Erreur inattendue'
}

/** Manage Hugging Face exports list, export and GPT-2 import workflows. */
export function useModelExport() {
  const [exports, setExports] = useState<ModelExportRecord[]>([])
  const [isLoading, setIsLoading] = useState(true)
  const [isExporting, setIsExporting] = useState(false)
  const [isImporting, setIsImporting] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [lastExport, setLastExport] = useState<ModelExportRecord | null>(null)
  const [lastImport, setLastImport] = useState<ModelImportResult | null>(null)

  const clearError = useCallback(() => setError(null), [])

  const loadExports = useCallback(async () => {
    setError(null)
    try {
      setExports(await modelExportApi.listExports())
    } catch (cause) {
      setError(toMessage(cause))
    } finally {
      setIsLoading(false)
    }
  }, [])

  const exportCheckpoint = useCallback(async (payload: ModelExportPayload) => {
    setIsExporting(true)
    setError(null)
    try {
      const record = await modelExportApi.exportCheckpoint(payload)
      setLastExport(record)
      setExports((previous) => [record, ...previous.filter((item) => item.exportId !== record.exportId)])
    } catch (cause) {
      setError(toMessage(cause))
    } finally {
      setIsExporting(false)
    }
  }, [])

  const importPretrainedWeights = useCallback(async (payload: ModelImportPayload) => {
    setIsImporting(true)
    setError(null)
    try {
      const checkpoint = await modelExportApi.importPretrainedWeights(payload)
      setLastImport(checkpoint)
    } catch (cause) {
      setError(toMessage(cause))
    } finally {
      setIsImporting(false)
    }
  }, [])

  useEffect(() => {
    let cancelled = false
    const timer = window.setTimeout(() => {
      void (async () => {
        try {
          const records = await modelExportApi.listExports()
          if (!cancelled) setExports(records)
        } catch (cause) {
          if (!cancelled) setError(toMessage(cause))
        } finally {
          if (!cancelled) setIsLoading(false)
        }
      })()
    }, 0)
    return () => {
      cancelled = true
      window.clearTimeout(timer)
    }
  }, [])

  return {
    exports,
    isLoading,
    isExporting,
    isImporting,
    error,
    lastExport,
    lastImport,
    loadExports,
    exportCheckpoint,
    importPretrainedWeights,
    clearError,
  }
}
