import { useQuery, useQueryClient } from '@tanstack/react-query'
import { type ReactNode, useCallback, useEffect, useMemo, useState } from 'react'
import { getMe } from '../api/auth'
import { clearWorkingCopy } from '../features/workbench/session'
import { AuthContext, type AuthContextValue } from './context'
import { clearToken, getToken, setToken } from './token'

export function AuthProvider({ children }: { children: ReactNode }) {
  const [token, setTokenState] = useState<string | null>(() => getToken())
  const queryClient = useQueryClient()

  const meQuery = useQuery({
    queryKey: ['me'],
    queryFn: getMe,
    enabled: token !== null,
    retry: false,
  })

  const logout = useCallback(() => {
    clearToken()
    clearWorkingCopy()
    setTokenState(null)
    queryClient.clear()
  }, [queryClient])

  const login = useCallback(
    (newToken: string) => {
      setToken(newToken)
      setTokenState(newToken)
      void queryClient.invalidateQueries({ queryKey: ['me'] })
    },
    [queryClient],
  )

  useEffect(() => {
    const onUnauthorized = () => {
      clearWorkingCopy()
      setTokenState(null)
      queryClient.clear()
    }
    window.addEventListener('auth:unauthorized', onUnauthorized)
    return () => window.removeEventListener('auth:unauthorized', onUnauthorized)
  }, [queryClient])

 
  useEffect(() => {
    if (token !== null && meQuery.isError) logout()
  }, [token, meQuery.isError, logout])

  const value = useMemo<AuthContextValue>(
    () => ({
      user: meQuery.data ?? null,
      isLoading: token !== null && meQuery.isLoading,
      isAuthenticated: token !== null && meQuery.isSuccess,
      login,
      logout,
    }),
    [token, meQuery.data, meQuery.isLoading, meQuery.isSuccess, login, logout],
  )

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
}
