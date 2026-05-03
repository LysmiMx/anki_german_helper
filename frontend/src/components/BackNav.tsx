import { Link } from 'react-router-dom';

interface BackNavProps {
  /** Primary back link (e.g. parent page). If omitted, only home link is shown. */
  to?: string;
  label?: string;
}

export default function BackNav({ to, label }: BackNavProps) {
  return (
    <nav className="flex items-center gap-3 text-sm text-gray-500">
      <Link to="/" className="hover:text-blue-600 transition-colors">
        ← Home
      </Link>
      {to && label && (
        <>
          <span className="text-gray-300">/</span>
          <Link to={to} className="hover:text-blue-600 transition-colors">
            {label}
          </Link>
        </>
      )}
    </nav>
  );
}
