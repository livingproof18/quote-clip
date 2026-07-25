"use client";

import {
  forwardRef,
  useEffect,
  useImperativeHandle,
  useRef,
  useState,
} from "react";
import { loadYouTubeIframeApi } from "@/lib/youtube-iframe-api";
import styles from "./transcriber.module.css";

export type YouTubePlayerHandle = {
  getCurrentTime: () => number | null;
  getDuration: () => number | null;
  isReady: () => boolean;
};

type YouTubePlayerProps = {
  videoId: string | null;
  onDurationChange: (durationSeconds: number | null) => void;
  onReadyChange: (isReady: boolean) => void;
};

type PlayerStatus = "idle" | "loading" | "ready" | "error";

function removeChildren(element: HTMLElement): void {
  while (element.firstChild) {
    element.removeChild(element.firstChild);
  }
}

export const YouTubePlayer = forwardRef<YouTubePlayerHandle, YouTubePlayerProps>(
  function YouTubePlayer({ videoId, onDurationChange, onReadyChange }, ref) {
    const hostRef = useRef<HTMLDivElement | null>(null);
    const playerRef = useRef<YT.Player | null>(null);
    const [status, setStatus] = useState<PlayerStatus>("idle");

    useImperativeHandle(
      ref,
      () => ({
        getCurrentTime: () => {
          if (status !== "ready" || !playerRef.current) {
            return null;
          }

          const currentTime = playerRef.current.getCurrentTime();
          return Number.isFinite(currentTime) ? currentTime : null;
        },
        getDuration: () => {
          if (status !== "ready" || !playerRef.current) {
            return null;
          }

          const duration = playerRef.current.getDuration();
          return Number.isFinite(duration) && duration > 0 ? duration : null;
        },
        isReady: () => status === "ready" && playerRef.current !== null,
      }),
      [status],
    );

    useEffect(() => {
      onReadyChange(false);
      onDurationChange(null);

      const host = hostRef.current;
      if (!host) {
        return;
      }

      if (playerRef.current) {
        playerRef.current.destroy();
        playerRef.current = null;
      }
      removeChildren(host);

      if (!videoId) {
        setStatus("idle");
        return;
      }

      let isCancelled = false;
      setStatus("loading");

      const playerMount = document.createElement("div");
      host.appendChild(playerMount);

      loadYouTubeIframeApi()
        .then((api) => {
          if (isCancelled) {
            return;
          }

          const player = new api.Player(playerMount, {
            videoId,
            width: "100%",
            height: "100%",
            playerVars: {
              rel: 0,
              modestbranding: 1,
              playsinline: 1,
            },
            events: {
              onReady: (event) => {
                if (isCancelled) {
                  return;
                }

                playerRef.current = event.target;
                setStatus("ready");
                onReadyChange(true);

                const duration = event.target.getDuration();
                onDurationChange(Number.isFinite(duration) && duration > 0 ? duration : null);
              },
              onError: (event) => {
                console.warn("YouTube player error", event.data);
                if (isCancelled) {
                  return;
                }

                setStatus("error");
                onReadyChange(false);
                onDurationChange(null);
              },
            },
          });

          playerRef.current = player;
        })
        .catch((error: unknown) => {
          console.error("Unable to load the YouTube IFrame API", error);
          if (isCancelled) {
            return;
          }

          setStatus("error");
          onReadyChange(false);
          onDurationChange(null);
        });

      return () => {
        isCancelled = true;
        onReadyChange(false);
        onDurationChange(null);

        if (playerRef.current) {
          playerRef.current.destroy();
          playerRef.current = null;
        }

        removeChildren(host);
      };
    }, [videoId, onDurationChange, onReadyChange]);

    return (
      <div className={styles.playerFrame}>
        <div ref={hostRef} className={styles.playerMount} aria-hidden={!videoId} />

        {status === "idle" ? (
          <div className={styles.playerOverlay}>Paste a YouTube video URL and select Load video.</div>
        ) : null}

        {status === "loading" ? (
          <div className={styles.playerOverlay} aria-live="polite">
            {"Loading video player\u2026"}
          </div>
        ) : null}

        {status === "error" ? (
          <div className={styles.playerOverlay} role="alert">
            This video could not be loaded. It may be unavailable or may not permit embedding.
          </div>
        ) : null}
      </div>
    );
  },
);
