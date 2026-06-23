import { useEffect, useState } from 'react'
import { useTranslation } from 'react-i18next'
import { useNavigate } from 'react-router-dom'
import { useAuth } from '../../../../auth/context'
import { ConfirmDialog } from '../../../workbench/ConfirmDialog'

export function useHasTokens(needsSandbox: boolean): boolean {
  const { user } = useAuth()
  if (user === null) return false
  return user.has_tinvest_token && (!needsSandbox || user.has_sandbox_token)
}

export function TokenGateModal({ needsSandbox }: { needsSandbox: boolean }) {
  const { t } = useTranslation()
  const navigate = useNavigate()
  const hasTokens = useHasTokens(needsSandbox)
  const { user } = useAuth()
  const [open, setOpen] = useState(false)

  useEffect(() => {
    if (user !== null && !hasTokens) setOpen(true)
  }, [user, hasTokens])

  return (
    <ConfirmDialog
      opened={open}
      title={t('config.noToken.title')}
      message={t(needsSandbox ? 'config.noToken.messageSandbox' : 'config.noToken.message')}
      cancelLabel={t('config.noToken.neverMind')}
      onClose={() => setOpen(false)}
      actions={[{ label: t('config.noToken.setIt'), onClick: () => navigate('/account') }]}
    />
  )
}
