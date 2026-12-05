export interface Todo {
  id: number;
  text: string;
  completed: boolean;
  createdAt: Date;
}

export class TodoManager {
  private todos: Todo[] = [];
  private idCounter: number = 1;

  addTodo(text: string): Todo {
    if (typeof text !== 'string' || text.trim() === '') {
      throw new Error('Todo text must be a non-empty string');
    }
    const todo: Todo = {
      id: this.idCounter++,
      text: text.trim(),
      completed: false,
      createdAt: new Date(),
    };
    this.todos.push(todo);
    return todo;
  }

  removeTodo(id: number): boolean {
    const index = this.todos.findIndex((todo) => todo.id === id);
    if (index === -1) return false;
    this.todos.splice(index, 1);
    return true;
  }

  toggleTodo(id: number): boolean {
    const todo = this.todos.find((item) => item.id === id);
    if (!todo) return false;
    todo.completed = !todo.completed;
    return true;
  }

  getTodos(): Todo[] {
    return [...this.todos];
  }

  getCompletedTodos(): Todo[] {
    return this.todos.filter((todo) => todo.completed);
  }

  getPendingTodos(): Todo[] {
    return this.todos.filter((todo) => !todo.completed);
  }

  clearCompleted(): number {
    const before = this.todos.length;
    this.todos = this.todos.filter((todo) => !todo.completed);
    return before - this.todos.length;
  }
}
