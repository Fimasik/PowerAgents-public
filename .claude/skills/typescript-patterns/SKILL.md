---
name: typescript-patterns
description: Use whenever writing, typing, refactoring or reviewing TypeScript code in a React, Next.js or Fastify project, even one handler or component ("типизируй обработчик", "убери any", "review these types") - load it before writing the code. Type and API patterns and pitfalls. Not for a quick syntax question.
---

# TypeScript Patterns

Best practices for React/Next.js frontend and Node/Fastify backend with TypeScript strict mode.

## Strict Mode Configuration

```json
{
  "compilerOptions": {
    "strict": true,
    "noImplicitAny": true,
    "strictNullChecks": true,
    "noUncheckedIndexedAccess": true,
    "exactOptionalPropertyTypes": true
  }
}
```

## Zod Validation Patterns

### Request Validation (Fastify)

```typescript
import { z } from 'zod';

// Schema definition
const CreateUserSchema = z.object({
  email: z.string().email(),
  name: z.string().min(2).max(100),
  role: z.enum(['user', 'admin']).default('user'),
});

type CreateUserInput = z.infer<typeof CreateUserSchema>;

// Fastify route with validation
fastify.post<{ Body: CreateUserInput }>('/users', {
  schema: {
    body: zodToJsonSchema(CreateUserSchema),
  },
}, async (request, reply) => {
  const validated = CreateUserSchema.parse(request.body);
  // ...
});
```

### Environment Variables

```typescript
const envSchema = z.object({
  DATABASE_URL: z.string().url(),
  API_KEY: z.string().min(1),
  PORT: z.coerce.number().default(3000),
  NODE_ENV: z.enum(['development', 'production', 'test']).default('development'),
});

export const env = envSchema.parse(process.env);
```

## React Component Typing

### Functional Components

```typescript
interface ButtonProps {
  variant?: 'primary' | 'secondary' | 'destructive';
  size?: 'sm' | 'md' | 'lg';
  isLoading?: boolean;
  children: React.ReactNode;
  onClick?: () => void;
}

export const Button: React.FC<ButtonProps> = ({
  variant = 'primary',
  size = 'md',
  isLoading = false,
  children,
  onClick,
}) => {
  // implementation
};
```

### Event Handlers

```typescript
// Form events
const handleSubmit = (e: React.FormEvent<HTMLFormElement>) => {
  e.preventDefault();
};

// Input events
const handleChange = (e: React.ChangeEvent<HTMLInputElement>) => {
  setValue(e.target.value);
};

// Mouse events
const handleClick = (e: React.MouseEvent<HTMLButtonElement>) => {
  // ...
};

// Keyboard events
const handleKeyDown = (e: React.KeyboardEvent<HTMLInputElement>) => {
  if (e.key === 'Enter') {
    // ...
  }
};
```

### Generic Components

```typescript
interface ListProps<T> {
  items: T[];
  renderItem: (item: T, index: number) => React.ReactNode;
  keyExtractor: (item: T) => string;
  emptyMessage?: string;
}

export function List<T>({
  items,
  renderItem,
  keyExtractor,
  emptyMessage = 'No items',
}: ListProps<T>) {
  if (items.length === 0) {
    return <div>{emptyMessage}</div>;
  }

  return (
    <ul>
      {items.map((item, index) => (
        <li key={keyExtractor(item)}>
          {renderItem(item, index)}
        </li>
      ))}
    </ul>
  );
}
```

## API Response Types

### Standard Response Format

```typescript
interface ApiResponse<T> {
  data: T;
  message?: string;
}

interface ApiError {
  error: string;
  code: string;
  details?: Record<string, string[]>;
}

interface PaginatedResponse<T> {
  data: T[];
  pagination: {
    page: number;
    limit: number;
    total: number;
    totalPages: number;
  };
}
```

### Type-Safe API Client

```typescript
async function apiClient<T>(
  endpoint: string,
  options?: RequestInit
): Promise<ApiResponse<T>> {
  const response = await fetch(`/api${endpoint}`, {
    headers: {
      'Content-Type': 'application/json',
      ...options?.headers,
    },
    ...options,
  });

  if (!response.ok) {
    const error: ApiError = await response.json();
    throw new ApiClientError(error);
  }

  return response.json();
}

// Usage
const { data: users } = await apiClient<User[]>('/users');
```

## State Management Patterns

### React Query with Types

```typescript
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';

// Query hook
export function useUsers() {
  return useQuery<User[], Error>({
    queryKey: ['users'],
    queryFn: () => apiClient<User[]>('/users').then(r => r.data),
  });
}

// Mutation hook
export function useCreateUser() {
  const queryClient = useQueryClient();

  return useMutation<User, Error, CreateUserInput>({
    mutationFn: (input) =>
      apiClient<User>('/users', {
        method: 'POST',
        body: JSON.stringify(input),
      }).then(r => r.data),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['users'] });
    },
  });
}
```

### Zustand Store

```typescript
import { create } from 'zustand';

interface AuthState {
  user: User | null;
  isAuthenticated: boolean;
  login: (user: User) => void;
  logout: () => void;
}

export const useAuthStore = create<AuthState>((set) => ({
  user: null,
  isAuthenticated: false,
  login: (user) => set({ user, isAuthenticated: true }),
  logout: () => set({ user: null, isAuthenticated: false }),
}));
```

## Utility Types

### Common Patterns

```typescript
// Make all properties optional recursively
type DeepPartial<T> = {
  [P in keyof T]?: T[P] extends object ? DeepPartial<T[P]> : T[P];
};

// Extract non-null type
type NonNullableFields<T> = {
  [P in keyof T]: NonNullable<T[P]>;
};

// Create type from array values
const ROLES = ['user', 'admin', 'moderator'] as const;
type Role = typeof ROLES[number]; // 'user' | 'admin' | 'moderator'

// Discriminated unions
type Result<T, E = Error> =
  | { success: true; data: T }
  | { success: false; error: E };
```

## What to Avoid

```typescript
// BAD: Using 'any'
function process(data: any) { ... }

// GOOD: Use 'unknown' and narrow
function process(data: unknown) {
  if (isValidData(data)) {
    // data is now typed
  }
}

// BAD: Type assertions without guards
const user = data as User;

// GOOD: Type guards
function isUser(data: unknown): data is User {
  return typeof data === 'object' && data !== null && 'id' in data;
}

// BAD: Ignoring null checks
const name = user.profile.name; // might be undefined

// GOOD: Optional chaining with fallback
const name = user?.profile?.name ?? 'Anonymous';
```
