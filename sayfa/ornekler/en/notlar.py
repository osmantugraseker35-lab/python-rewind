"""Why do the grades of two students get mixed up?"""


class Student:
    def __init__(self, name, grades=[]):
        self.name = name
        self.grades = grades

    def grade(self, score):
        self.grades.append(score)

    def average(self):
        return sum(self.grades) / len(self.grades)


deniz = Student("Deniz")
evren = Student("Evren")

for score in (90, 95, 100):
    deniz.grade(score)

for score in (40, 55):
    evren.grade(score)

for student in (deniz, evren):
    print(student.name, student.average())
