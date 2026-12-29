import { useAccessibility } from '../../providers/AccessibilityProvider'
import type { StudentVerifiedImageItem } from '../../types/vision'

interface AccessibleExamImageProps {
  image: StudentVerifiedImageItem
}

/**
 * Student-safe visual presentation component.
 * Renders ONLY faculty-verified descriptions and supports voice-assistant narration.
 */
export function AccessibleExamImage({ image }: AccessibleExamImageProps) {
  const { preferences } = useAccessibility()

  const handleSpeak = () => {
    if (typeof window === 'undefined' || !('speechSynthesis' in window)) return
    window.speechSynthesis.cancel()
    const utterance = new SpeechSynthesisUtterance(image.spoken_narration)
    utterance.rate = preferences.speech_rate
    utterance.pitch = preferences.speech_pitch
    window.speechSynthesis.speak(utterance)
  }

  return (
    <figure className="rounded-md border border-slate-300 bg-white p-4 space-y-3">
      {image.signed_url && (
        <img
          src={image.signed_url}
          alt={
            image.is_verified
              ? image.alt_text_short ?? 'Verified question diagram'
              : 'Image awaiting verified accessible description'
          }
          className="max-h-72 rounded object-contain"
        />
      )}

      <figcaption className="text-sm text-slate-900 space-y-2">
        {image.is_verified ? (
          <>
            <p className="font-semibold">
              Verified image description
            </p>
            <p>{image.spoken_narration}</p>
          </>
        ) : (
          <p role="note" className="text-slate-700 italic">
            Accessible description pending faculty verification.
          </p>
        )}

        <button
          type="button"
          onClick={handleSpeak}
          className="rounded border border-slate-300 bg-slate-50 px-3 py-1.5 text-xs font-medium text-slate-900 hover:bg-slate-100"
        >
          Describe image aloud
        </button>
      </figcaption>
    </figure>
  )
}
