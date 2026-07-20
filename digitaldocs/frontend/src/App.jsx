import { lazy, Suspense } from 'react'
import { Routes, Route, Navigate } from 'react-router-dom'
import Navbar from './components/Navbar.jsx'
import Footer from './components/Footer.jsx'

const Home = lazy(() => import('./pages/Home.jsx'))
const Features = lazy(() => import('./pages/Features.jsx'))
const About = lazy(() => import('./pages/About.jsx'))
const Contact = lazy(() => import('./pages/Contact.jsx'))
const MasterLogin = lazy(() => import('./pages/MasterLogin.jsx'))
const UserLogin = lazy(() => import('./pages/UserLogin.jsx'))
const MasterDashboard = lazy(() => import('./pages/MasterDashboard.jsx'))
const UserDashboard = lazy(() => import('./pages/UserDashboard.jsx'))
const SchemeWorkflow = lazy(() => import('./pages/SchemeWorkflow.jsx'))
const MeraKisanWorkflow = lazy(() => import('./pages/MeraKisanWorkflow.jsx'))

function PublicLayout({ children }) {
  return (
    <div className="app-shell">
      <Navbar />
      <main className="app-main">{children}</main>
      <Footer />
    </div>
  )
}

function PageFallback() {
  return <div className="page-fallback" aria-busy="true">Loading…</div>
}

export default function App() {
  return (
    <Suspense fallback={<PageFallback />}>
      <Routes>
        <Route path="/" element={<PublicLayout><Home /></PublicLayout>} />
        <Route path="/features" element={<PublicLayout><Features /></PublicLayout>} />
        <Route path="/about" element={<PublicLayout><About /></PublicLayout>} />
        <Route path="/contact" element={<PublicLayout><Contact /></PublicLayout>} />
        <Route path="/master-login" element={<PublicLayout><MasterLogin /></PublicLayout>} />
        <Route path="/user-login" element={<PublicLayout><UserLogin /></PublicLayout>} />
        <Route path="/admin-login" element={<Navigate to="/master-login" replace />} />

        <Route path="/master/dashboard" element={<MasterDashboard />} />
        <Route path="/user/dashboard" element={<UserDashboard />} />
        <Route path="/user/scheme/mera-kisan" element={<MeraKisanWorkflow />} />
        <Route path="/user/scheme/mera-khas" element={<Navigate to="/user/scheme/mera-kisan" replace />} />
        <Route path="/user/scheme/:schemeId" element={<SchemeWorkflow />} />
      </Routes>
    </Suspense>
  )
}
