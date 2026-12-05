// Bug: removeTodo tests the found index for truthiness. Index 0 is falsy, so
// the first todo can never be removed (and a missing id, -1, removes the last).
export class TodoManager {
  constructor() {
    this.todos = [];
    this.idCounter = 1;
  }

  addTodo(text) {
    if (typeof text !== 'string' || text.trim() === '') {
      throw new Error('Todo text must be a non-empty string');
    }
    const todo = {
      id: this.idCounter++,
      text: text.trim(),
      completed: false,
      createdAt: new Date(),
    };
    this.todos.push(todo);
    return todo;
  }

  removeTodo(id) {
    const index = this.todos.findIndex((todo) => todo.id === id);
    if (!index) return false;
    this.todos.splice(index, 1);
    return true;
  }

  toggleTodo(id) {
    const todo = this.todos.find((item) => item.id === id);
    if (!todo) return false;
    todo.completed = !todo.completed;
    return true;
  }

  getTodos() {
    return [...this.todos];
  }

  getCompletedTodos() {
    return this.todos.filter((todo) => todo.completed);
  }

  getPendingTodos() {
    return this.todos.filter((todo) => !todo.completed);
  }

  clearCompleted() {
    const before = this.todos.length;
    this.todos = this.todos.filter((todo) => !todo.completed);
    return before - this.todos.length;
  }
}

export default TodoManager;
