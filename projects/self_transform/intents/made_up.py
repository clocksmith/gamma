"""Made-up messages to a library, for practice only. Nobody took them from anywhere. They test the form of the prompt and of the answers, and no skill."""
SOLVED = {
    'book_overdue': ['I forgot to bring my book back last week', 'My novel was due on Monday and I still have it', 'What happens now that my loan ran out 3 days ago?'],
    'card_lost': ['I think I left my library card on the bus', 'My card is gone, can someone else borrow with it?', 'Where do I report a missing card?'],
    'card_renew': ['My library card runs out this month', 'How do I extend my membership for another year?', 'Is there a form to renew the card?'],
    'fine_wrong': ['You charged me for a book that I returned on time', 'Why is there a fee of 4 on my account?', 'This fine must be a mistake'],
    'hours_holiday': ['Are you open on New Year?', 'When do you close the day before a holiday?', 'Is the library shut next Monday?'],
    'loan_extend': ['Can I keep this book two more weeks?', 'I need longer to finish the novel', 'How often can one loan be extended?'],
    'page_damaged': ['My child tore a page of the picture book', 'I spilled coffee on a book from you', 'The book was already damaged when I got it'],
    'printer_broken': ['The printer on the second floor eats my paper', 'Nothing comes out when I print', 'Your printer says it has no ink'],
    'reserve_book': ['Can you hold a book for me until Friday?', 'I want to be next in line for that title', 'How do I put a book on hold?'],
    'room_booking': ['Is there a quiet room for six people?', 'I would like to book the study room', 'Can our club meet at the library on Tuesday?'],
    'suggest_title': ['You should buy the new atlas', 'Could the library order a book that you lack?', 'Where can I propose a title?'],
    'wifi_access': ['What is the password for the wireless network?', 'My laptop does not connect at the library', 'Does the internet cost anything here?'],
}
ASKED = [('My book should have been back yesterday, what now?', 'book_overdue'), ('Somebody stole my purse with the library card in it', 'card_lost'),
         ('I would like the study room for\nour group of 5', 'room_booking'), ('Can I have 10 more days with the {novel}?', 'loan_extend')]


def parts():
    row = lambda pairs: [dict(id=n, text=text, label=label) for n, (text, label) in enumerate(pairs)]
    return row([(t, label) for label, texts in SOLVED.items() for t in texts]), row(ASKED)
