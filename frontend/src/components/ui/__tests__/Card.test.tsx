import { render, screen } from '@testing-library/react'
import { Card, CardHeader } from '../Card'

describe('Card', () => {
  it('renders children', () => {
    render(<Card>Card content</Card>)
    expect(screen.getByText('Card content')).toBeInTheDocument()
  })

  it('applies default padding (md)', () => {
    const { container } = render(<Card>Content</Card>)
    expect(container.firstChild).toHaveClass('p-6')
  })

  it('applies no padding', () => {
    const { container } = render(<Card padding="none">Content</Card>)
    expect(container.firstChild).not.toHaveClass('p-4')
    expect(container.firstChild).not.toHaveClass('p-6')
    expect(container.firstChild).not.toHaveClass('p-8')
  })

  it('applies sm padding', () => {
    const { container } = render(<Card padding="sm">Content</Card>)
    expect(container.firstChild).toHaveClass('p-4')
  })

  it('applies lg padding', () => {
    const { container } = render(<Card padding="lg">Content</Card>)
    expect(container.firstChild).toHaveClass('p-8')
  })

  it('applies custom className', () => {
    const { container } = render(<Card className="custom">Content</Card>)
    expect(container.firstChild).toHaveClass('custom')
  })
})

describe('CardHeader', () => {
  it('renders title', () => {
    render(<CardHeader title="Test Title" />)
    expect(screen.getByText('Test Title')).toBeInTheDocument()
  })

  it('renders description', () => {
    render(<CardHeader title="Title" description="A description" />)
    expect(screen.getByText('A description')).toBeInTheDocument()
  })

  it('renders without description', () => {
    const { container } = render(<CardHeader title="Title" />)
    expect(container.querySelectorAll('p')).toHaveLength(0)
  })

  it('renders action', () => {
    render(<CardHeader title="Title" action={<button>Action</button>} />)
    expect(screen.getByText('Action')).toBeInTheDocument()
  })
})
