// How a file reads in a list: its size and an icon for its kind.

export function formatSize(bytes) {
	if (!bytes) return '—'
	if (bytes < 1024) return `${bytes} B`
	if (bytes < 1024 * 1024) return `${Math.round(bytes / 1024)} KB`
	return `${(bytes / (1024 * 1024)).toFixed(1)} MB`
}

const ICONS = [
	[/\.(png|jpe?g|gif|webp|svg|heic)$/i, 'lucide-image'],
	[/\.(webm|m4a|ogg|mp3|wav)$/i, 'lucide-mic'],
	[/\.(xlsx?|csv|ods)$/i, 'lucide-file-spreadsheet'],
	[/\.(pdf|docx?|odt|txt|md|rtf)$/i, 'lucide-file-text'],
	[/\.(zip|rar|7z|tar|gz)$/i, 'lucide-file-archive'],
]

export function fileIcon(name) {
	return ICONS.find(([pattern]) => pattern.test(name || ''))?.[1] || 'lucide-file'
}
