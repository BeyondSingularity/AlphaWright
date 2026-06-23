import { useEffect, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import {
  type Alpha,
  type AlphaCreate,
  useCreateAlpha,
  useDeleteAlpha,
  useUpdateAlpha,
} from '../../api/alphas'
import type { Template } from '../../api/catalog'
import { useLocale } from '../../i18n/useLocale'
import {
  deriveDirty,
  deriveMode,
  type EditorSession,
  EMPTY_SESSION,
  loadWorkingCopy,
  saveWorkingCopy,
  toWorkingCopy,
} from './session'

export function useEditorSession(
  routeId: number | null,
  boundAlpha: Alpha | null,
  isValid: boolean,
  notFound: boolean,
) {
  const locale = useLocale()
  const navigate = useNavigate()
  const createMut = useCreateAlpha()
  const updateMut = useUpdateAlpha()
  const deleteMut = useDeleteAlpha()

  const [session, setSession] = useState<EditorSession>(() => {
    const wc = loadWorkingCopy()
    return wc === null ? EMPTY_SESSION : { ...EMPTY_SESSION, ...wc }
  })
  const [pending, setPending] = useState<(() => void) | null>(null)
  const [deleteTarget, setDeleteTarget] = useState<number | null>(null)

  useEffect(() => {
    saveWorkingCopy(toWorkingCopy(session))
  }, [session])

  useEffect(() => {
    if (routeId !== null && notFound) {
      setSession(EMPTY_SESSION)
      navigate('/', { replace: true })
    }
  }, [routeId, notFound, navigate])

  useEffect(() => {
    setSession((s) => {
      if (routeId === null) return s.boundAlphaId === null ? s : { ...s, boundAlphaId: null }
      if (s.boundAlphaId === routeId) return s
      if (boundAlpha === null) return s
      return {
        boundAlphaId: routeId,
        template: null,
        promoted: false,
        formula: boundAlpha.formula,
        name: boundAlpha.name,
        description: boundAlpha.description ?? '',
      }
    })
  }, [routeId, boundAlpha])

  const mode = deriveMode(session)
  const saved =
    boundAlpha !== null
      ? {
          formula: boundAlpha.formula,
          name: boundAlpha.name,
          description: boundAlpha.description ?? '',
        }
      : null
  const dirty = deriveDirty(session, saved)

  const setFormula = (formula: string) => {
    setSession((s) => {
      if (formula === s.formula) return s 
      if (s.template !== null && !s.promoted && formula !== s.template.formula) {
        return {
          ...s,
          formula,
          promoted: true,
          name: s.name === '' ? s.template.name[locale] : s.name,
        }
      }
      return { ...s, formula }
    })
  }

  const setName = (name: string) => setSession((s) => ({ ...s, name }))

  const setDescription = (description: string) => setSession((s) => ({ ...s, description }))

  const applyTranslation = (dsl: string, prompt: string) => {
    setSession((s) => ({
      ...s,
      template: null,
      promoted: true,
      formula: dsl,
      description: s.description === '' ? prompt : s.description,
    }))
  }

  const requestReplace = (action: () => void) => {
    if (dirty) setPending(() => action)
    else action()
  }

  const openTemplate = (template: Template) => {
    requestReplace(() => {
      setSession({ ...EMPTY_SESSION, template, formula: template.formula })
      navigate('/')
    })
  }

  const openAlpha = (alpha: Alpha) => {
    if (alpha.id === session.boundAlphaId) return
    requestReplace(() => {
      setSession({
        boundAlphaId: alpha.id,
        template: null,
        promoted: false,
        formula: alpha.formula,
        name: alpha.name,
        description: alpha.description ?? '',
      })
      navigate(`/alphas/${alpha.id}`)
    })
  }

  const newDraft = () => {
    requestReplace(() => {
      setSession(EMPTY_SESSION)
      navigate('/')
    })
  }

  const buildPayload = (): AlphaCreate => {
    if (mode === 'template' && session.template !== null) {
      return {
        name: session.template.name[locale],
        formula: session.template.formula,
        description: session.template.description[locale] || null,
      }
    }
    return {
      name: session.name,
      formula: session.formula,
      description: session.description === '' ? null : session.description,
    }
  }

  const saveBlockedReason: 'formula' | 'name' | null =
    mode === 'template' ? null : !isValid ? 'formula' : session.name.trim() === '' ? 'name' : null
  const canSave = saveBlockedReason === null

  const save = async () => {
    const payload = buildPayload()
    if (session.boundAlphaId !== null) {
      const updated = await updateMut.mutateAsync({ id: session.boundAlphaId, payload })
      setSession((s) => ({
        ...s,
        name: updated.name,
        formula: updated.formula,
        description: updated.description ?? '',
      }))
    } else {
      const created = await createMut.mutateAsync(payload)
      setSession({
        boundAlphaId: created.id,
        template: null,
        promoted: false,
        formula: created.formula,
        name: created.name,
        description: created.description ?? '',
      })
      navigate(`/alphas/${created.id}`)
    }
  }

  const saveAndProceed = async () => {
    try {
      await save()
    } catch {
      return 
    }
    const action = pending
    setPending(null)
    action?.()
  }

  const discardAndProceed = () => {
    const action = pending
    setPending(null)
    action?.()
  }

  const cancelGuard = () => setPending(null)

  const requestDelete = (alphaId: number) => setDeleteTarget(alphaId)
  const cancelDelete = () => setDeleteTarget(null)
  const confirmDelete = async () => {
    const target = deleteTarget
    setDeleteTarget(null)
    if (target === null) return
    try {
      await deleteMut.mutateAsync(target)
    } catch {
      return
    }
    if (session.boundAlphaId === target) {
      setSession(EMPTY_SESSION)
      navigate('/')
    }
  }

  return {
    state: session,
    mode,
    dirty,
    boundAlpha,
    setFormula,
    setName,
    setDescription,
    applyTranslation,
    openTemplate,
    openAlpha,
    newDraft,
    canSave,
    saveBlockedReason,
    save,
    saving: createMut.isPending || updateMut.isPending,
    guardOpen: pending !== null,
    saveAndProceed,
    discardAndProceed,
    cancelGuard,
    deleteTarget,
    requestDelete,
    confirmDelete,
    cancelDelete,
  }
}
