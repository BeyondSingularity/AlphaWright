import { Center, Text } from '@mantine/core'

export function Logo({ size = 28 }: { size?: number }) {
  return (
    <Center
      w={size}
      h={size}
      bg="brand.5"
      style={{ borderRadius: 'var(--mantine-radius-sm)', flexShrink: 0 }}
    >
      <Text component="span" fw={700} c="black" lh={1} style={{ fontSize: size * 0.62 }}>
        α
      </Text>
    </Center>
  )
}
