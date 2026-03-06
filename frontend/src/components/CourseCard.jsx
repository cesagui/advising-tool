export default function CourseCard({ course, onRemove }) {
  return (
    <div className="flex items-center justify-between py-2 px-3 rounded bg-neutral-800 border border-neutral-700">
      <div className="flex items-center gap-4 min-w-0">
        <span className="text-xs text-neutral-400 uppercase tracking-wide whitespace-nowrap">
          {course.code}
        </span>
        <span className="text-sm text-white truncate">{course.name}</span>
      </div>
      <div className="flex items-center gap-3 ml-4 shrink-0">
        <span className="text-xs text-neutral-400 whitespace-nowrap">
          {course.units} units
        </span>
        {onRemove && (
          <button
            onClick={() => onRemove(course)}
            className="text-neutral-500 hover:text-red-400 transition-colors text-lg leading-none"
            aria-label="Remove course"
          >
            &times;
          </button>
        )}
      </div>
    </div>
  )
}
