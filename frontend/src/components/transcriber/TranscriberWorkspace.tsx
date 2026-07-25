"use client";

import type { KeyboardEvent } from "react";
import { useCallback, useEffect, useRef, useState } from "react";
import { getTranscriptionTimeoutMilliseconds } from "@/lib/api/config";
import { timeoutError } from "@/lib/api/api-error";
import {
  isTranscriptionApiError,
  transcribeSelection as requestTranscription,
} from "@/lib/api/transcription-client";
import {
  formatDuration,
  formatTimestamp,
  getConfiguredMaxClipDurationSeconds,
  parseTimestamp,
} from "@/lib/timestamps";
import { parseYouTubeVideoId } from "@/lib/youtube-url";
import type { TranscriptionResponse } from "@/types/transcription-api";
import { ClipControls } from "./ClipControls";
import { TranscriptEditor } from "./TranscriptEditor";
import { YouTubePlayer, type YouTubePlayerHandle } from "./YouTubePlayer";
import styles from "./transcriber.module.css";

export type TranscriptionStatus = "idle" | "loading" | "success" | "error" | "cancelled";

type ClipboardStatus = "idle" | "copied" | "error";

type SelectionValidation = {
  isValid: boolean;
  startSeconds: number | null;
  endSeconds: number | null;
  requestUrl: string | null;
};

export type ResultMetadata = {
  language: string | null;
  languageProbability: number | null;
  model: string;
  durationSeconds: number;
  segmentCount: number | null;
};

type ActiveRequest = {
  id: number;
  controller: AbortController;
  timeoutId: number;
  reason: "active" | "cancelled" | "timeout";
};

const MAX_CLIP_DURATION_SECONDS = getConfiguredMaxClipDurationSeconds();
const VIDEO_DURATION_TOLERANCE_SECONDS = 0.5;

function maxClipDurationMessage(): string {
  if (MAX_CLIP_DURATION_SECONDS === 600) {
    return "The selected clip cannot be longer than 10 minutes.";
  }

  return `The selected clip cannot be longer than ${formatDuration(MAX_CLIP_DURATION_SECONDS)}.`;
}

export function TranscriberWorkspace() {
  const playerRef = useRef<YouTubePlayerHandle | null>(null);
  const copyTimerRef = useRef<number | null>(null);
  const requestIdRef = useRef(0);
  const activeRequestRef = useRef<ActiveRequest | null>(null);
  const [youtubeUrl, setYoutubeUrl] = useState("");
  const [loadedVideoId, setLoadedVideoId] = useState<string | null>(null);
  const [urlError, setUrlError] = useState<string | null>(null);
  const [isPlayerReady, setIsPlayerReady] = useState(false);
  const [playerDuration, setPlayerDuration] = useState<number | null>(null);
  const [startInput, setStartInput] = useState("");
  const [endInput, setEndInput] = useState("");
  const [startError, setStartError] = useState<string | null>(null);
  const [endError, setEndError] = useState<string | null>(null);
  const [rangeError, setRangeError] = useState<string | null>(null);
  const [transcript, setTranscript] = useState("");
  const [transcriptionStatus, setTranscriptionStatus] = useState<TranscriptionStatus>("idle");
  const [operationError, setOperationError] = useState<string | null>(null);
  const [resultMetadata, setResultMetadata] = useState<ResultMetadata | null>(null);
  const [clipboardStatus, setClipboardStatus] = useState<ClipboardStatus>("idle");
  const [clipboardError, setClipboardError] = useState<string | null>(null);

  const isTranscribing = transcriptionStatus === "loading";
  const parsedStart = parseTimestamp(startInput);
  const parsedEnd = parseTimestamp(endInput);
  const durationSeconds = parsedStart !== null && parsedEnd !== null && parsedEnd > parsedStart ? parsedEnd - parsedStart : null;
  const durationLabel = durationSeconds !== null ? `Selected duration: ${formatDuration(durationSeconds)}` : null;

  const handleReadyChange = useCallback((ready: boolean) => {
    setIsPlayerReady(ready);
  }, []);

  const handleDurationChange = useCallback((duration: number | null) => {
    setPlayerDuration(duration);
  }, []);

  useEffect(() => {
    return () => {
      if (copyTimerRef.current !== null) {
        window.clearTimeout(copyTimerRef.current);
      }
      if (activeRequestRef.current !== null) {
        activeRequestRef.current.reason = "cancelled";
        activeRequestRef.current.controller.abort();
        window.clearTimeout(activeRequestRef.current.timeoutId);
        activeRequestRef.current = null;
      }
      requestIdRef.current += 1;
    };
  }, []);

  function resetTranscriptState(): void {
    setTranscript("");
    setTranscriptionStatus("idle");
    setOperationError(null);
    setResultMetadata(null);
    setClipboardStatus("idle");
    setClipboardError(null);
  }

  function loadVideo(): void {
    const videoId = parseYouTubeVideoId(youtubeUrl);
    if (!videoId) {
      setUrlError("Enter a valid YouTube video URL.");
      return;
    }

    const trimmedUrl = youtubeUrl.trim();
    setUrlError(null);
    setLoadedVideoId(videoId);
    setYoutubeUrl(trimmedUrl);
    setIsPlayerReady(false);
    setPlayerDuration(null);
    setStartInput("");
    setEndInput("");
    setStartError(null);
    setEndError(null);
    setRangeError(null);
    resetTranscriptState();
  }

  function handleUrlKeyDown(event: KeyboardEvent<HTMLInputElement>): void {
    if (event.key === "Enter") {
      event.preventDefault();
      if (!isTranscribing) {
        loadVideo();
      }
    }
  }

  function handleStartChange(value: string): void {
    setStartInput(value);
    setStartError(null);
    setRangeError(null);
  }

  function handleEndChange(value: string): void {
    setEndInput(value);
    setEndError(null);
    setRangeError(null);
  }

  function captureTimestamp(target: "start" | "end"): void {
    const currentTime = playerRef.current?.getCurrentTime() ?? null;
    if (!playerRef.current?.isReady() || currentTime === null) {
      setRangeError("Load a video before capturing timestamps.");
      return;
    }

    const formattedTime = formatTimestamp(currentTime);
    if (target === "start") {
      setStartInput(formattedTime);
      setStartError(null);
    } else {
      setEndInput(formattedTime);
      setEndError(null);
    }
    setRangeError(null);
  }

  function validateSelection(): SelectionValidation {
    let isValid = true;
    const requestUrl = youtubeUrl.trim();
    const currentVideoId = parseYouTubeVideoId(requestUrl);
    const startSeconds = parseTimestamp(startInput);
    const endSeconds = parseTimestamp(endInput);

    setStartError(null);
    setEndError(null);
    setRangeError(null);

    if (!loadedVideoId) {
      setUrlError("Load a valid YouTube video before transcribing.");
      isValid = false;
    } else if (!currentVideoId) {
      setUrlError("Enter a valid YouTube video URL.");
      isValid = false;
    } else if (currentVideoId !== loadedVideoId) {
      setUrlError("The URL has changed. Load the new video before transcribing.");
      isValid = false;
    }

    if (startSeconds === null) {
      setStartError("Enter a valid start time.");
      isValid = false;
    }

    if (endSeconds === null) {
      setEndError("Enter a valid end time.");
      isValid = false;
    }

    if (startSeconds !== null && endSeconds !== null) {
      const selectedDuration = endSeconds - startSeconds;

      if (endSeconds <= startSeconds) {
        setRangeError("The end time must be after the start time.");
        isValid = false;
      } else if (selectedDuration > MAX_CLIP_DURATION_SECONDS) {
        setRangeError(maxClipDurationMessage());
        isValid = false;
      } else if (
        playerDuration !== null &&
        endSeconds > playerDuration + VIDEO_DURATION_TOLERANCE_SECONDS
      ) {
        setEndError("The end time cannot exceed the video duration.");
        isValid = false;
      }
    }

    return {
      isValid,
      startSeconds,
      endSeconds,
      requestUrl: currentVideoId === loadedVideoId ? requestUrl : null,
    };
  }

  async function transcribeSelection(): Promise<void> {
    const validation = validateSelection();
    if (
      !validation.isValid ||
      !loadedVideoId ||
      validation.startSeconds === null ||
      validation.endSeconds === null ||
      validation.requestUrl === null
    ) {
      return;
    }

    if (activeRequestRef.current !== null) {
      activeRequestRef.current.reason = "cancelled";
      activeRequestRef.current.controller.abort();
      window.clearTimeout(activeRequestRef.current.timeoutId);
    }

    const requestId = requestIdRef.current + 1;
    requestIdRef.current = requestId;
    const controller = new AbortController();
    const timeoutId = window.setTimeout(() => {
      if (activeRequestRef.current?.id === requestId) {
        activeRequestRef.current.reason = "timeout";
        controller.abort();
      }
    }, getTranscriptionTimeoutMilliseconds());

    activeRequestRef.current = {
      id: requestId,
      controller,
      timeoutId,
      reason: "active",
    };

    setTranscriptionStatus("loading");
    setOperationError(null);
    setClipboardStatus("idle");
    setClipboardError(null);

    try {
      const result = await requestTranscription({
        youtube_url: validation.requestUrl,
        start_seconds: validation.startSeconds,
        end_seconds: validation.endSeconds,
        include_segments: true,
      }, {
        signal: controller.signal,
      });

      if (requestIdRef.current !== requestId) {
        return;
      }

      setTranscript(result.text);
      setResultMetadata(toResultMetadata(result));
      setTranscriptionStatus("success");
    } catch (error: unknown) {
      if (requestIdRef.current !== requestId) {
        return;
      }

      const activeRequest = activeRequestRef.current;
      if (error instanceof DOMException && error.name === "AbortError") {
        if (activeRequest?.reason === "cancelled") {
          setTranscriptionStatus("cancelled");
          setOperationError(null);
          return;
        }

        const timedOut = timeoutError();
        setTranscriptionStatus("error");
        setOperationError(timedOut.message);
        return;
      }

      if (isTranscriptionApiError(error)) {
        if (error.kind === "configuration" || error.kind === "invalid-response") {
          console.error("Transcription client error", error);
        }
        setOperationError(error.message);
      } else {
        console.error("Unexpected transcription request failure", error);
        setOperationError("The transcription service could not complete the request.");
      }

      setTranscriptionStatus("error");
    } finally {
      if (activeRequestRef.current?.id === requestId) {
        window.clearTimeout(activeRequestRef.current.timeoutId);
        activeRequestRef.current = null;
      }
    }
  }

  function cancelTranscription(): void {
    if (activeRequestRef.current === null) {
      return;
    }

    activeRequestRef.current.reason = "cancelled";
    activeRequestRef.current.controller.abort();
    window.clearTimeout(activeRequestRef.current.timeoutId);
    setTranscriptionStatus("cancelled");
    setOperationError(null);
  }

  async function copyTranscript(): Promise<void> {
    if (!transcript.trim()) {
      return;
    }

    setClipboardError(null);

    if (!navigator.clipboard?.writeText) {
      setClipboardStatus("error");
      setClipboardError("Automatic copying is unavailable. Select and copy the text manually.");
      return;
    }

    try {
      await navigator.clipboard.writeText(transcript);
      setClipboardStatus("copied");

      if (copyTimerRef.current !== null) {
        window.clearTimeout(copyTimerRef.current);
      }

      copyTimerRef.current = window.setTimeout(() => {
        setClipboardStatus("idle");
        copyTimerRef.current = null;
      }, 2000);
    } catch (error: unknown) {
      console.error("Clipboard write failed", error);
      setClipboardStatus("error");
      setClipboardError("Automatic copying is unavailable. Select and copy the text manually.");
    }
  }

  function clearTranscript(): void {
    setTranscript("");
    setTranscriptionStatus("idle");
    setOperationError(null);
    setResultMetadata(null);
    setClipboardStatus("idle");
    setClipboardError(null);
  }

  function toResultMetadata(response: TranscriptionResponse): ResultMetadata {
    return {
      language: response.language,
      languageProbability: response.language_probability,
      model: response.model,
      durationSeconds: response.clip.duration_seconds,
      segmentCount: response.segments?.length ?? null,
    };
  }

  return (
    <div className={styles.workspace}>
      <section className={styles.panel} aria-labelledby="video-heading">
        <div className={styles.panelHeader}>
          <p className={styles.kicker}>Video</p>
          <h2 id="video-heading">Load a YouTube video</h2>
        </div>

        <div className={styles.fieldGroup}>
          <label htmlFor="youtube-url">YouTube URL</label>
          <div className={styles.urlControls}>
            <input
              id="youtube-url"
              type="url"
              value={youtubeUrl}
              onChange={(event) => {
                setYoutubeUrl(event.target.value);
                setUrlError(null);
              }}
              onKeyDown={handleUrlKeyDown}
              placeholder="https://www.youtube.com/watch?v=VIDEO_ID"
              disabled={isTranscribing}
              aria-invalid={urlError ? "true" : "false"}
              aria-describedby={urlError ? "youtube-url-error" : "youtube-url-help"}
            />
            <button type="button" onClick={loadVideo} disabled={isTranscribing}>
              Load video
            </button>
          </div>
          <p id="youtube-url-help" className={styles.helpText}>
            Watch, shortened, Shorts, and embed URLs are supported. The video is only loaded after you select Load video.
          </p>
          {urlError ? (
            <p id="youtube-url-error" className={styles.errorText} role="alert">
              {urlError}
            </p>
          ) : null}
        </div>

        <YouTubePlayer
          ref={playerRef}
          videoId={loadedVideoId}
          onDurationChange={handleDurationChange}
          onReadyChange={handleReadyChange}
        />
      </section>

      <ClipControls
        startInput={startInput}
        endInput={endInput}
        startError={startError}
        endError={endError}
        rangeError={rangeError}
        durationLabel={durationLabel}
        isPlayerReady={isPlayerReady}
        isBusy={isTranscribing}
        onStartChange={handleStartChange}
        onEndChange={handleEndChange}
        onCaptureStart={() => captureTimestamp("start")}
        onCaptureEnd={() => captureTimestamp("end")}
        onTranscribe={transcribeSelection}
        onCancel={cancelTranscription}
      />

      <TranscriptEditor
        transcript={transcript}
        status={transcriptionStatus}
        operationError={operationError}
        resultMetadata={resultMetadata}
        clipboardStatus={clipboardStatus}
        clipboardError={clipboardError}
        isBusy={isTranscribing}
        onTranscriptChange={setTranscript}
        onCopy={copyTranscript}
        onClear={clearTranscript}
      />
    </div>
  );
}
