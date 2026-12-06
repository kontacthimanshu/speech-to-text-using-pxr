"""Recognition service: matcher, dictionary and rejection rule to a RecognitionResult."""

from pare.recognition.result import RecognitionResult
from pare.recognition.service import recognise, recognise_batch

__all__ = ["RecognitionResult", "recognise", "recognise_batch"]
