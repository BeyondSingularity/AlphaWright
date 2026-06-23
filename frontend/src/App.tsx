import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom'
import { ProtectedRoute } from './auth/ProtectedRoute'
import { AppShell } from './components/AppShell'
import { AccountPage } from './features/account/AccountPage'
import { LoginPage } from './features/auth/LoginPage'
import { RegisterPage } from './features/auth/RegisterPage'
import { BacktestArea } from './features/backtests/BacktestArea'
import { ForwardArea } from './features/forward/ForwardArea'
import { ReplayArea } from './features/replays/ReplayArea'
import { TestsLayout } from './features/tests/TestsLayout'
import { Workbench } from './features/workbench/Workbench'

export function App() {
  return (
    <BrowserRouter>
      <Routes>
        <Route element={<AppShell />}>
          <Route path="/login" element={<LoginPage />} />
          <Route path="/register" element={<RegisterPage />} />
          <Route element={<ProtectedRoute />}>
            <Route path="/" element={<Workbench />} />
            <Route path="/editor" element={<Workbench />} />
            <Route path="/alphas/:id" element={<Workbench />} />
            <Route path="/tests" element={<TestsLayout />}>
              <Route index element={<Navigate to="backtests" replace />} />
              <Route path="backtests" element={<BacktestArea />} />
              <Route path="backtests/:id" element={<BacktestArea />} />
              <Route path="replays" element={<ReplayArea />} />
              <Route path="replays/:id" element={<ReplayArea />} />
              <Route path="forward" element={<ForwardArea />} />
              <Route path="forward/:id" element={<ForwardArea />} />
            </Route>
            <Route path="/account" element={<AccountPage />} />
          </Route>
          <Route path="*" element={<Navigate to="/" replace />} />
        </Route>
      </Routes>
    </BrowserRouter>
  )
}
