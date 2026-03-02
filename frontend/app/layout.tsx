import type { Metadata } from 'next'
import './globals.css'

export const metadata: Metadata = {
  title: 'PetStore - AI-Powered Pet Shopping',
  description: 'Shop for your pets with AI assistant help',
}

export default function RootLayout({
  children,
}: {
  children: React.Node
}) {
  return (
    <html lang="en">
      <body>{children}</body>
    </html>
  )
}
