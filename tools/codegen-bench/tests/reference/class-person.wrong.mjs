// Bug: getInfo reads a property the constructor never sets (fullName), so the
// name is missing from the formatted string.
export class Person {
  constructor(name, age, email) {
    this.name = name;
    this.age = age;
    this.email = email;
  }

  getInfo() {
    return `Name: ${this.fullName}, Age: ${this.age}, Email: ${this.email}`;
  }
}
