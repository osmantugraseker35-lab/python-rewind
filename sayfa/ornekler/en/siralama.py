"""Bubble sort. Click `j` or `numbers` and watch it move along the timeline."""

import random


def bubble_sort(numbers):
    end = len(numbers) - 1
    while end > 0:
        swapped = 0
        for j in range(end):
            if numbers[j] > numbers[j + 1]:
                numbers[j], numbers[j + 1] = numbers[j + 1], numbers[j]
                swapped = j
        end = swapped
    return numbers


random.seed(4)
shuffled = [random.randrange(100) for _ in range(24)]
print(bubble_sort(shuffled))
