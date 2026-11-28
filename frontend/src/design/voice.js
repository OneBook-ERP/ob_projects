// A voice note is an ordinary private file on the task, told apart by its name.
// Matches VOICE_NOTE_PREFIX in ob_projects/api/cards.py.
export const VOICE_NOTE_PREFIX = 'voice-note-'
export const MAX_VOICE_SECONDS = 5 * 60

// Chrome, Edge and Firefox record Opus in WebM; Safari only records MP4/AAC.
const FORMATS = [
	{ mime: 'audio/webm;codecs=opus', extension: 'webm' },
	{ mime: 'audio/webm', extension: 'webm' },
	{ mime: 'audio/mp4', extension: 'm4a' },
	{ mime: 'audio/ogg;codecs=opus', extension: 'ogg' },
]

export function canRecord() {
	return Boolean(globalThis.navigator?.mediaDevices?.getUserMedia && globalThis.MediaRecorder)
}

export function recordingFormat() {
	return FORMATS.find((format) => MediaRecorder.isTypeSupported(format.mime)) || { mime: '', extension: 'webm' }
}

export function isVoiceNote(file) {
	return Boolean(file?.file_name?.startsWith(VOICE_NOTE_PREFIX))
}

export function voiceNoteFile(blob, extension) {
	// Digits only, e.g. 202611281830. (A bracketed regex here would read to Tailwind as a class.)
	const stamp = new Date().toISOString().slice(0, 16).split(/\D/).join('')
	return new File([blob], `${VOICE_NOTE_PREFIX}${stamp}.${extension}`, { type: blob.type })
}

export function clock(seconds) {
	const whole = Math.max(0, Math.round(seconds))
	return `${Math.floor(whole / 60)}:${String(whole % 60).padStart(2, '0')}`
}
