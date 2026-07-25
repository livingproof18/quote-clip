declare global {
  namespace YT {
    class Player {
      constructor(element: HTMLElement, options: PlayerOptions);
      destroy(): void;
      getCurrentTime(): number;
      getDuration(): number;
    }

    type PlayerOptions = {
      videoId: string;
      width?: string | number;
      height?: string | number;
      playerVars?: PlayerVars;
      events?: PlayerEvents;
    };

    type PlayerVars = {
      rel?: 0 | 1;
      modestbranding?: 0 | 1;
      playsinline?: 0 | 1;
    };

    type PlayerEvents = {
      onReady?: (event: PlayerEvent) => void;
      onError?: (event: PlayerErrorEvent) => void;
    };

    type PlayerEvent = {
      target: Player;
    };

    type PlayerErrorEvent = {
      data: number;
      target: Player;
    };
  }

  interface Window {
    YT?: typeof YT;
    onYouTubeIframeAPIReady?: () => void;
    __PLAYWRIGHT_YOUTUBE_STUB__?: {
      setCurrentTime(value: number): void;
      players: unknown[];
    };
  }
}

export {};
