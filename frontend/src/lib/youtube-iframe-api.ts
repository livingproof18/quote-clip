let apiPromise: Promise<typeof YT> | null = null;

export function loadYouTubeIframeApi(): Promise<typeof YT> {
  if (typeof window === "undefined") {
    return Promise.reject(new Error("The YouTube IFrame API can only load in a browser."));
  }

  if (window.YT?.Player) {
    return Promise.resolve(window.YT);
  }

  if (apiPromise) {
    return apiPromise;
  }

  apiPromise = new Promise((resolve, reject) => {
    const existingCallback = window.onYouTubeIframeAPIReady;

    window.onYouTubeIframeAPIReady = () => {
      existingCallback?.();

      if (window.YT?.Player) {
        resolve(window.YT);
        return;
      }

      apiPromise = null;
      reject(new Error("The YouTube IFrame API loaded without a player constructor."));
    };

    const existingScript = document.querySelector<HTMLScriptElement>(
      'script[src="https://www.youtube.com/iframe_api"]',
    );

    if (existingScript) {
      existingScript.addEventListener(
        "error",
        () => {
          apiPromise = null;
          reject(new Error("The YouTube IFrame API script could not be loaded."));
        },
        { once: true },
      );
      return;
    }

    const script = document.createElement("script");
    script.src = "https://www.youtube.com/iframe_api";
    script.async = true;
    script.onerror = () => {
      apiPromise = null;
      reject(new Error("The YouTube IFrame API script could not be loaded."));
    };
    document.head.appendChild(script);
  });

  return apiPromise;
}
