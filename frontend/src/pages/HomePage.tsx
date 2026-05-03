import { Link } from 'react-router-dom';

export default function HomePage() {
  return (
    <div className="max-w-4xl mx-auto p-8 space-y-8">
      <h1 className="text-4xl font-bold text-center">German Anki Helper</h1>
      
      <div className="grid md:grid-cols-2 gap-8 mt-12">
        <Link 
          to="/input"
          className="border-2 border-blue-500 rounded-xl p-8 hover:bg-blue-50 transition-colors flex flex-col items-center text-center space-y-4"
        >
          <h2 className="text-2xl font-semibold text-blue-700">Live Mode</h2>
          <p className="text-gray-600">
            Generate cards one by one. Ideal for adding words as you encounter them during reading or watching.
          </p>
        </Link>

        <Link 
          to="/input/bulk"
          className="border-2 border-green-500 rounded-xl p-8 hover:bg-green-50 transition-colors flex flex-col items-center text-center space-y-4"
        >
          <h2 className="text-2xl font-semibold text-green-700">Focused Session Mode</h2>
          <p className="text-gray-600">
            Add multiple words at once and generate them in a batch. Great for processing vocabulary lists after class.
          </p>
        </Link>
      </div>
    </div>
  );
}
