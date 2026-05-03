import { BrowserRouter, Routes, Route } from 'react-router-dom';
import HomePage from './pages/HomePage';
import InputPage from './pages/InputPage';
import BulkInputPage from './pages/BulkInputPage';
import GenerationProgressPage from './pages/GenerationProgressPage';
import ReviewPage from './pages/ReviewPage';
import CardEditorPage from './pages/CardEditorPage';
import DeliveryPage from './pages/DeliveryPage';
import SettingsPage from './pages/SettingsPage';

export default function App() {
  return (
    <BrowserRouter>
      <Routes>
        <Route path="/" element={<HomePage />} />
        <Route path="/input" element={<InputPage />} />
        <Route path="/input/bulk" element={<BulkInputPage />} />
        <Route path="/generate/:jobId" element={<GenerationProgressPage />} />
        <Route path="/review/:sessionId" element={<ReviewPage />} />
        <Route path="/review/:sessionId/:cardId/edit" element={<CardEditorPage />} />
        <Route path="/delivery/:sessionId" element={<DeliveryPage />} />
        <Route path="/settings" element={<SettingsPage />} />
      </Routes>
    </BrowserRouter>
  );
}
