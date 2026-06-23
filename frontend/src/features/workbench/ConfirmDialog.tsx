import { Button, Group, Modal, Text } from '@mantine/core'
import type { ReactNode } from 'react'

export interface DialogAction {
  label: string
  onClick: () => void
  color?: string
  disabled?: boolean
}

export function ConfirmDialog({
  opened,
  title,
  message,
  cancelLabel,
  onClose,
  actions,
}: {
  opened: boolean
  title: string
  message: ReactNode
  cancelLabel: string
  onClose: () => void
  actions: DialogAction[]
}) {
  return (
    <Modal opened={opened} onClose={onClose} title={title} centered>
      <Text size="sm" component="div">
        {message}
      </Text>
      <Group justify="flex-end" mt="lg">
        <Button variant="default" onClick={onClose}>
          {cancelLabel}
        </Button>
        {actions.map((action) => (
          <Button
            key={action.label}
            color={action.color}
            disabled={action.disabled}
            onClick={action.onClick}
          >
            {action.label}
          </Button>
        ))}
      </Group>
    </Modal>
  )
}
