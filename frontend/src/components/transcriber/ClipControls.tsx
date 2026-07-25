"use client";

import styles from "./transcriber.module.css";

type ClipControlsProps = {
  startInput: string;
  endInput: string;
  startError: string | null;
  endError: string | null;
  rangeError: string | null;
  durationLabel: string | null;
  isPlayerReady: boolean;
  isBusy: boolean;
  onStartChange: (value: string) => void;
  onEndChange: (value: string) => void;
  onCaptureStart: () => void;
  onCaptureEnd: () => void;
  onTranscribe: () => void;
  onCancel: () => void;
};

export function ClipControls({
  startInput,
  endInput,
  startError,
  endError,
  rangeError,
  durationLabel,
  isPlayerReady,
  isBusy,
  onStartChange,
  onEndChange,
  onCaptureStart,
  onCaptureEnd,
  onTranscribe,
  onCancel,
}: ClipControlsProps) {
  const startDescription = ["timestamp-help", startError ? "start-error" : null]
    .filter(Boolean)
    .join(" ");
  const endDescription = ["timestamp-help", endError ? "end-error" : null]
    .filter(Boolean)
    .join(" ");

  return (
    <section className={styles.panel} aria-labelledby="selection-heading">
      <div className={styles.panelHeader}>
        <p className={styles.kicker}>Selection</p>
        <h2 id="selection-heading">Choose the clip</h2>
      </div>

      <p id="timestamp-help" className={styles.helpText}>
        Use seconds, MM:SS, or HH:MM:SS. Captured player times are rounded to one decimal place.
      </p>

      <div className={styles.fieldGroup}>
        <label htmlFor="start-time">Start timestamp</label>
        <div className={styles.inlineControls}>
          <input
            id="start-time"
            type="text"
            value={startInput}
            onChange={(event) => onStartChange(event.target.value)}
            placeholder="00:00.0"
            disabled={isBusy}
            aria-invalid={startError ? "true" : "false"}
            aria-describedby={startDescription}
          />
          <button type="button" onClick={onCaptureStart} disabled={isBusy || !isPlayerReady}>
            Set start to current time
          </button>
        </div>
        {startError ? (
          <p id="start-error" className={styles.errorText} role="alert">
            {startError}
          </p>
        ) : null}
      </div>

      <div className={styles.fieldGroup}>
        <label htmlFor="end-time">End timestamp</label>
        <div className={styles.inlineControls}>
          <input
            id="end-time"
            type="text"
            value={endInput}
            onChange={(event) => onEndChange(event.target.value)}
            placeholder="01:15.5"
            disabled={isBusy}
            aria-invalid={endError ? "true" : "false"}
            aria-describedby={endDescription}
          />
          <button type="button" onClick={onCaptureEnd} disabled={isBusy || !isPlayerReady}>
            Set end to current time
          </button>
        </div>
        {endError ? (
          <p id="end-error" className={styles.errorText} role="alert">
            {endError}
          </p>
        ) : null}
      </div>

      {durationLabel ? <p className={styles.duration}>{durationLabel}</p> : null}

      {rangeError ? (
        <p className={styles.errorText} role="alert">
          {rangeError}
        </p>
      ) : null}

      <button type="button" className={styles.primaryButton} onClick={onTranscribe} disabled={isBusy}>
        {isBusy ? "Transcribing\u2026" : "Transcribe selection"}
      </button>

      {isBusy ? (
        <button type="button" className={styles.secondaryButton} onClick={onCancel}>
          Cancel transcription
        </button>
      ) : null}
    </section>
  );
}
