export default function Avatar({ label, large = false }) {
  return <div className={`avatar ${large ? 'avatar--large' : ''}`} aria-label={`${label} profile picture`}>{label}</div>
}
