import { Center, Loader } from '@mantine/core'
import { Navigate, Outlet } from 'react-router-dom'
import { useAuth } from './context'

export function ProtectedRoute() {
  const { isAuthenticated, isLoading } = useAuth()
  if (isLoading) {
    return (
      <Center mih={200}>
        <Loader />
      </Center>
    )
  }
  return isAuthenticated ? <Outlet /> : <Navigate to="/login" replace />
}
