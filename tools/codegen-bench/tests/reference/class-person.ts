export interface IPerson {
  name: string;
  age: number;
  email: string;
  getInfo(): string;
}

export class Person implements IPerson {
  name: string;
  age: number;
  email: string;

  constructor(name: string, age: number, email: string) {
    this.name = name;
    this.age = age;
    this.email = email;
  }

  getInfo(): string {
    return `Name: ${this.name}, Age: ${this.age}, Email: ${this.email}`;
  }
}
