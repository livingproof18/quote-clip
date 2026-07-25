"use client";

import type { TranscriptionStatus } from "./TranscriberWorkspace";
import type { ResultMetadata } from "./TranscriberWorkspace";
import styles from "./transcriber.module.css";

type ClipboardStatus = "idle" | "copied" | "error";

type TranscriptEditorProps = {
  transcript: string;
  status: TranscriptionStatus;
  operationError: string | null;
  resultMetadata: ResultMetadata | null;
  clipboardStatus: ClipboardStatus;
  clipboardError: string | null;
  isBusy: boolean;
  onTranscriptChange: (value: string) => void;
  onCopy: () => void;
  onClear: () => void;
};

function statusMessage(status: TranscriptionStatus, hasSpeech: boolean): string {
  if (status === "loading") {
    return "Extracting and transcribing the selected audio. This can take longer on the first request.";
  }

  if (status === "success") {
    return hasSpeech
      ? "Transcript ready. You can edit or copy it below."
      : "No speech was detected in the selected section.";
  }

  if (status === "cancelled") {
    return "Transcription request cancelled.";
  }

  if (status === "error") {
    return "The transcription request did not complete.";
  }

  return "No transcript yet. Load a video, choose a range, and transcribe the selection.";
}

export function TranscriptEditor({
  transcript,
  status,
  operationError,
  resultMetadata,
  clipboardStatus,
  clipboardError,
  isBusy,
  onTranscriptChange,
  onCopy,
  onClear,
}: TranscriptEditorProps) {
  const isLoading = status === "loading";
  const hasTranscript = transcript.trim().length > 0;

  return (
    <section className={styles.panel} aria-labelledby="transcript-heading" aria-busy={isLoading}>
      <div className={styles.panelHeader}>
        <p className={styles.kicker}>Transcript</p>
        <h2 id="transcript-heading">Edit and copy text</h2>
      </div>

      <p className={styles.statusText} aria-live="polite">
        {statusMessage(status, hasTranscript)}
      </p>

      {resultMetadata ? <p className={styles.metadata}>{formatMetadata(resultMetadata)}</p> : null}

      {operationError ? (
        <p className={styles.errorText} role="alert">
          {operationError}
        </p>
      ) : null}

      <div className={styles.fieldGroup}>
        <label htmlFor="transcript-text">Editable transcript</label>
        <textarea
          id="transcript-text"
          value={transcript}
          onChange={(event) => onTranscriptChange(event.target.value)}
          placeholder="Your transcript will appear here. You can edit it before copying."
          className={styles.transcriptArea}
          readOnly={isBusy}
        />
      </div>

      <div className={styles.transcriptMeta}>
        <span>{transcript.length} characters</span>
        <span aria-live="polite">{clipboardStatus === "copied" ? "Copied!" : ""}</span>
      </div>

      {clipboardError ? (
        <p className={styles.errorText} role="alert">
          {clipboardError}
        </p>
      ) : null}

      <div className={styles.actionRow}>
        <button type="button" onClick={onCopy} disabled={!hasTranscript}>
          {clipboardStatus === "copied" ? "Copied!" : "Copy transcript"}
        </button>
        <button type="button" className={styles.secondaryButton} onClick={onClear} disabled={!hasTranscript || isBusy}>
          Clear transcript
        </button>
      </div>
    </section>
  );
}

function formatMetadata(metadata: ResultMetadata): string {
  const parts = [
    metadata.language ? `Language: ${metadata.language}` : null,
    typeof metadata.languageProbability === "number"
      ? `Confidence: ${Math.min(100, Math.max(0, metadata.languageProbability * 100)).toFixed(1)}%`
      : null,
    `Model: ${metadata.model}`,
    `Duration: ${metadata.durationSeconds.toFixed(1)}s`,
    metadata.segmentCount !== null ? `Segments: ${metadata.segmentCount}` : null,
  ];

  return parts.filter((part): part is string => part !== null).join(" · ");
}
