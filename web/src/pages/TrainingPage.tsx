import { useState } from "react";
import { Box } from "@/components/atoms/Box";
import { Stack } from "@/components/atoms/Stack";
import { Icon } from "@/components/atoms/Icon";
import { Alert } from "@/components/molecules/Alert";
import { ContentCard } from "@/components/molecules/ContentCard";
import { EmptyState } from "@/components/molecules/EmptyState";
import { StatGrid } from "@/components/molecules/StatGrid";
import { TabBar, type TabBarItem } from "@/components/molecules/TabBar";
import { PageHeader } from "@/components/organisms/PageHeader";
import { TrainingDashboard } from "@/components/organisms/TrainingDashboard";
import { TrainingCharts } from "@/components/organisms/TrainingCharts";
import { TrainingJobList } from "@/components/organisms/TrainingJobList";
import { TrainingCheckpointList } from "@/components/organisms/TrainingCheckpointList";
import {
  TrainingForm,
  type TrainingFormField,
} from "@/components/organisms/TrainingForm";
import { TrainingEvaluationPanel } from "@/components/organisms/TrainingEvaluationPanel";
import { useTrainingDashboard } from "@/hooks/useTrainingDashboard";
import type { TrainingDashboardState } from "@/types/training";

type TabId = "dashboard" | "charts" | "jobs" | "checkpoints" | "evaluate";

const TAB_ITEMS: TabBarItem<TabId>[] = [
  { id: "dashboard", label: "Tableau de bord", icon: "layout-dashboard-icon" },
  { id: "charts", label: "Graphiques", icon: "bar-chart-icon" },
  { id: "jobs", label: "Historique jobs", icon: "list-icon" },
  { id: "checkpoints", label: "Checkpoints", icon: "hard-drive-icon" },
  { id: "evaluate", label: "Evaluation", icon: "search-icon" },
];

export function TrainingPage() {
  const {
    jobs,
    activeJob,
    history,
    checkpoints,
    sftDatasets,
    isLoading,
    isSubmitting,
    isStreaming,
    error,
    preset,
    modelName,
    trainingMode,
    sftDataset,
    valRatio,
    batchSize,
    seqLen,
    maxSteps,
    lr,
    warmupSteps,
    evalInterval,
    checkpointInterval,
    dtype,
    evalPrompt,
    evalResult,
    isEvaluating,
    startTraining,
    cancelJob,
    resumeJob,
    selectJob,
    dismissJob,
    loadCheckpoints,
    evaluate,
    setFormField,
    clearError,
    refresh,
  } = useTrainingDashboard();

  const [activeTab, setActiveTab] = useState<TabId>("dashboard");

  const handleStartTraining = () => {
    void startTraining();
  };

  const handleCancel = (jobId: string) => {
    void cancelJob(jobId);
  };

  const handleResume = (jobId: string) => {
    void resumeJob(jobId);
  };

  const handleEvaluate = () => {
    if (!activeJob) return;
    void evaluate(activeJob.id, evalPrompt);
  };

  const handleFormChange = (
    field: TrainingFormField,
    value: string | number,
  ) => {
    switch (field) {
      case "preset":
        setFormField("preset", String(value));
        break;
      case "modelName":
        setFormField("modelName", String(value));
        break;
      case "trainingMode":
        setFormField("trainingMode", value as TrainingDashboardState["trainingMode"]);
        break;
      case "sftDataset":
        setFormField("sftDataset", String(value));
        break;
      case "valRatio":
        setFormField("valRatio", Number(value));
        break;
      case "dtype":
        setFormField("dtype", value as TrainingDashboardState["dtype"]);
        break;
      case "batchSize":
        setFormField("batchSize", Number(value));
        break;
      case "seqLen":
        setFormField("seqLen", Number(value));
        break;
      case "maxSteps":
        setFormField("maxSteps", Number(value));
        break;
      case "lr":
        setFormField("lr", Number(value));
        break;
      case "warmupSteps":
        setFormField("warmupSteps", Number(value));
        break;
      case "evalInterval":
        setFormField("evalInterval", Number(value));
        break;
      case "checkpointInterval":
        setFormField("checkpointInterval", Number(value));
        break;
    }
  };

  const activeJobs = jobs.filter(
    (job) => job.status === "pending" || job.status === "running",
  );
  const completedJobs = jobs.filter((job) => job.status === "completed");
  const failedJobs = jobs.filter((job) => job.status === "failed");

  return (
    <Box className="h-full overflow-auto">
      <Stack spacing="lg" className="p-4 lg:p-6">
        {error && (
          <Alert
            variant="error"
            title="Erreur"
            message={error}
            onDismiss={clearError}
          />
        )}

        <StatGrid
          variant="card"
          columns={4}
          items={[
            {
              label: "Jobs actifs",
              value: activeJobs.length,
              hint: "En cours ou en attente",
            },
            {
              label: "Termines",
              value: completedJobs.length,
              hint: "Entrainements reussis",
            },
            {
              label: "Echecs",
              value: failedJobs.length,
              hint: "Jobs en erreur",
            },
            {
              label: "Checkpoints",
              value: checkpoints.length,
              hint: "Sauvegardes disponibles",
            },
          ]}
        />

        <TabBar
          items={TAB_ITEMS}
          activeId={activeTab}
          onChange={setActiveTab}
        />

        {activeTab === "dashboard" && (
          <Stack spacing="lg">
            <TrainingDashboard
              job={activeJob}
              isStreaming={isStreaming}
              onStart={handleStartTraining}
              onCancel={
                activeJob ? () => handleCancel(activeJob.id) : undefined
              }
              onResume={
                activeJob?.status === "failed"
                  ? () => handleResume(activeJob.id)
                  : undefined
              }
              onDismiss={dismissJob}
            />
            {!activeJob && !isLoading && (
              <TrainingForm
                values={{
                  preset,
                  modelName,
                  trainingMode,
                  sftDataset,
                  valRatio,
                  batchSize,
                  seqLen,
                  maxSteps,
                  lr,
                  warmupSteps,
                  evalInterval,
                  checkpointInterval,
                  dtype,
                }}
                sftDatasets={sftDatasets}
                isSubmitting={isSubmitting}
                onChange={handleFormChange}
                onSubmit={handleStartTraining}
              />
            )}
            <PageHeader
              actions={[
                {
                  label: "Actualiser",
                  onClick: () => {
                    void refresh();
                  },
                  variant: "ghost",
                  leftIcon: (
                    <Icon name="refresh-cw-icon" size="sm" aria-hidden />
                  ),
                },
                {
                  label: isSubmitting ? "Demarrage..." : "Nouvel entrainement",
                  onClick: handleStartTraining,
                  variant: isSubmitting ? "primary" : "outline",
                  isLoading: isSubmitting,
                  leftIcon: <Icon name="play-icon" size="sm" aria-hidden />,
                },
              ]}
            />
          </Stack>
        )}

        {activeTab === "charts" &&
          (activeJob ? (
            <TrainingCharts
              history={history}
              currentProgress={activeJob.progress}
              maxSteps={
                activeJob.config?.trainingConfig?.maxSteps ??
                activeJob.progress.maxSteps
              }
              isStreaming={isStreaming}
            />
          ) : (
            <ContentCard>
              <EmptyState
                icon="bar-chart-icon"
                title="Aucun job selectionne"
                description={
                  'Selectionnez un job dans l\'onglet "Historique jobs" ou lancez un nouvel entrainement.'
                }
              />
            </ContentCard>
          ))}

        {activeTab === "jobs" && (
          <TrainingJobList
            jobs={jobs}
            activeJobId={activeJob?.id}
            isLoading={isLoading}
            onSelect={selectJob}
            onCancel={handleCancel}
            onResume={handleResume}
            onRefresh={() => {
              void refresh();
            }}
          />
        )}

        {activeTab === "checkpoints" && (
          <TrainingCheckpointList
            checkpoints={checkpoints}
            onRefresh={() => {
              void loadCheckpoints();
            }}
          />
        )}

        {activeTab === "evaluate" && (
          <TrainingEvaluationPanel
            hasActiveJob={Boolean(activeJob)}
            prompt={evalPrompt}
            result={evalResult}
            isEvaluating={isEvaluating}
            onPromptChange={(value) => setFormField("evalPrompt", value)}
            onEvaluate={handleEvaluate}
            onSuggestionSelect={(value) => setFormField("evalPrompt", value)}
          />
        )}
      </Stack>
    </Box>
  );
}
