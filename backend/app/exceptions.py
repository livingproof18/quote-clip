class ApplicationError(Exception):
    code = "APPLICATION_ERROR"
    message = "An application error occurred."

    def __init__(self, message: str | None = None) -> None:
        super().__init__(message or self.message)
        self.message = message or self.message


class InvalidMediaError(ApplicationError):
    code = "INVALID_NORMALIZED_AUDIO"
    message = "The normalized audio file is invalid."


class TemporaryStorageLimitExceededError(ApplicationError):
    code = "TEMP_STORAGE_LIMIT_EXCEEDED"
    message = "Temporary processing storage exceeded the configured limit."


class InsufficientTemporaryStorageError(ApplicationError):
    code = "INSUFFICIENT_TEMP_STORAGE"
    message = "Insufficient temporary storage is available."


class ServiceBusyError(ApplicationError):
    code = "SERVICE_BUSY"
    message = "The transcription service is busy. Try again shortly."


class MissingRuntimeDependencyError(ApplicationError):
    code = "MISSING_RUNTIME_DEPENDENCY"

    def __init__(self, dependency: str) -> None:
        self.dependency = dependency
        super().__init__(f"Required runtime dependency is unavailable: {dependency}.")


class ExtractionTimeoutError(ApplicationError):
    code = "EXTRACTION_TIMEOUT"
    message = "Audio extraction exceeded the configured timeout."


class ExtractionFailedError(ApplicationError):
    code = "EXTRACTION_FAILED"
    message = "The requested audio section could not be extracted."


class VideoPrivateError(ExtractionFailedError):
    code = "VIDEO_PRIVATE"
    message = "This video is private."


class VideoRestrictedError(ExtractionFailedError):
    code = "VIDEO_RESTRICTED"
    message = "This video is restricted and cannot be processed."


class VideoRegionRestrictedError(ExtractionFailedError):
    code = "VIDEO_REGION_RESTRICTED"
    message = "This video is not available in this region."


class VideoUnavailableError(ExtractionFailedError):
    code = "VIDEO_UNAVAILABLE"
    message = "This video is unavailable."


class LiveVideoUnsupportedError(ExtractionFailedError):
    code = "LIVE_VIDEO_UNSUPPORTED"
    message = "Live videos are not supported."


class AudioUnavailableError(ExtractionFailedError):
    code = "AUDIO_UNAVAILABLE"
    message = "No downloadable audio was available for this video."


class UnsupportedVideoError(ExtractionFailedError):
    code = "UNSUPPORTED_VIDEO"
    message = "This YouTube URL is unsupported."


class VideoDownloadFailedError(ExtractionFailedError):
    code = "VIDEO_DOWNLOAD_FAILED"
    message = "The video audio could not be downloaded."


class ExtractedAudioTooLargeError(ExtractionFailedError):
    code = "EXTRACTED_AUDIO_TOO_LARGE"
    message = "The extracted audio is larger than the configured limit."


class ExtractionOutputMissingError(ApplicationError):
    code = "EXTRACTION_OUTPUT_MISSING"
    message = "The extraction completed without producing an audio file."


class ExtractionOutputPathError(ApplicationError):
    code = "EXTRACTION_OUTPUT_PATH_INVALID"
    message = "The extraction produced an unexpected output path."


class AudioNormalizationTimeoutError(ApplicationError):
    code = "AUDIO_NORMALIZATION_TIMEOUT"
    message = "Audio normalization exceeded the configured timeout."


class AudioNormalizationFailedError(ApplicationError):
    code = "AUDIO_NORMALIZATION_FAILED"
    message = "The extracted audio could not be prepared for transcription."


class NormalizedAudioTooLargeError(AudioNormalizationFailedError):
    code = "NORMALIZED_AUDIO_TOO_LARGE"
    message = "The normalized audio is larger than the configured limit."


class AudioNormalizationOutputMissingError(ApplicationError):
    code = "AUDIO_NORMALIZATION_OUTPUT_MISSING"
    message = "Audio normalization completed without producing a WAV file."


class AudioNormalizationOutputPathError(ApplicationError):
    code = "AUDIO_NORMALIZATION_OUTPUT_PATH_INVALID"
    message = "Audio normalization produced an unexpected output path."


class TranscriptionModelUnavailableError(ApplicationError):
    code = "TRANSCRIPTION_MODEL_UNAVAILABLE"
    message = "The speech recognition model could not be loaded."


class TranscriptionFailedError(ApplicationError):
    code = "TRANSCRIPTION_FAILED"
    message = "The audio could not be transcribed."
