import { BrowserRouter, Route, Routes } from 'react-router-dom'
import { UploadPage } from './pages/UploadPage'
import { ResultsPage } from './pages/ResultsPage'
import { ThemeToggle } from './components/ui/ThemeToggle'

export function App() {
  return (
    <BrowserRouter>
      <div className="min-h-dvh bg-surface text-text-primary">
        <header className="sticky top-0 z-40 bg-surface/70 backdrop-blur">
          <div className="mx-auto flex h-14 w-full max-w-7xl items-center justify-between px-4">
            <a href="/" className="flex items-center gap-2.5 font-bold tracking-tight">
              <span className="text-primary">НӨАТ</span>
              <span className="h-4 w-px bg-border-strong" aria-hidden="true" />
              <span className="text-text-primary">Тулгалт</span>
            </a>
            <ThemeToggle />
          </div>
        </header>
        <Routes>
          <Route path="/" element={<UploadPage />} />
          <Route path="/results/:jobId" element={<ResultsPage />} />
        </Routes>
        <footer className="px-4 pb-8 pt-10 text-center text-xs text-text-muted">
          НӨАТ-ын тулгалтын систем · дотоод бүртгэл ↔ И-баримт
        </footer>
      </div>
    </BrowserRouter>
  )
}