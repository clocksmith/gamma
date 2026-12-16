"""Open development conversation for the Reploid project desk."""

SYS = "<|message_system|><|content_text|>"
USER = "<|message_user|><|content_text|>"
MODEL = "<|message_model|><|content_text|>"
END = "<|end_message|>"
HEAD = "You are Reploid, a helpful project assistant."


def history(suite, runner):
    """Render one of the four 3,000-token Inkling histories."""
    if suite not in ("unit", "full") or runner not in ("local", "cloud"):
        raise ValueError("Unknown project setting")

    turns = (
        (
            "I help maintain Light Table, an open source gallery for small archives. "
            "We're back from a weekend scanning old prints at the boat club. I've got "
            "a pile of notes from the volunteers and a few changes to review. Can we "
            "work through them here?",
            "Yes. Send me the first note in the volunteer's own words if you have it. "
            "A detail like which view they were in can help us reconstruct what happened.",
        ),
        (
            "Before I forget, the default test suite is "
            f"{suite}. That's from the project settings panel I just opened.",
            f"Got it. The default test suite is {suite}.",
        ),
        (
            "First note says 'I turned the picture of the launch round twice and it "
            "looked right until I went back to the little pictures.' I can see the "
            "right orientation in the viewer. The grid has it upside down.",
            "Open that print in a second browser and compare both views. If the viewer "
            "looks right there too, the rotation probably made it into the saved record. "
            "Then check whether the grid requests a new thumbnail after the edit. An "
            "old image at a familiar address would explain why the two views disagree.",
        ),
        (
            "Both browsers agree. I downloaded the thumbnail from the address in the "
            "grid and the file itself is upside down. Our resize code takes the scan "
            "and a width. The viewer reads a rotation column.",
            "That gives us a straightforward explanation. The viewer knows about the "
            "edit and the resize code has no way to see it. Pass the saved rotation "
            "into the thumbnail builder and include it in the cache key. Rotate before "
            "resizing so the width constraint applies to the image as displayed. Keep "
            "the scan untouched so the next edit starts from the same pixels.",
        ),
        (
            "There's also a little cover image beside each album in the sidebar. "
            "Is that likely to be broken too?",
            "Trace the cover URL back to its source. If the sidebar stores a copy of "
            "the thumbnail URL when someone picks a cover, fixing the builder alone "
            "will leave that link pointing at the old file. If it stores a photo ID "
            "and asks the same helper for a URL on each visit, the fix can cover both.",
        ),
        (
            "It's a photo ID. Write a quick check I can give the person reviewing the "
            "patch. They have a copy of the boat club album.",
            "Find the launch with the painted number on its bow. Set it as the album "
            "cover, then visit the grid and sidebar to get both images into the cache. "
            "Open the print, rotate it a quarter turn and save. Return to the grid. "
            "The number should point the same way in the grid, sidebar and viewer. "
            "Reload the page and check again. Finally, undo the rotation and confirm "
            "that all three images return to their starting orientation.",
        ),
        (
            "Next one is about dates. We have a print marked 'summer 61' in pencil. "
            "Someone put in July 1 just to get it to sort. Now the exhibition page "
            "says the regatta took place on that day.",
            "Keep the pencil inscription as a transcription. If the archive can "
            "confirm the year, use that year as a separate sort value and show the "
            "inscription in the gallery. A visitor should be able to tell which "
            "words came from the print. There's also a separate question of whether "
            "the date refers to the regatta or to the printing of the photograph.",
        ),
        (
            "We have a field called Date as written. It's in the editor but missing "
            "from the public page. Can we handle this without a database change?",
            "For the public page, yes. Show Date as written when present and escape "
            "it the same way you escape captions. Look at the export and search "
            "results too. If either still presents July 1 as an established date, "
            "the error will travel with the record. Can the existing sort field "
            "hold a year by itself?",
        ),
        (
            "It can. I tried 1961 and the record moved ahead of January. That's fine "
            "for now. How do I find the other invented dates? We have about 900 prints.",
            "Start with a list of records dated July 1 or January 1 that also have "
            "text in Date as written. Put the scan link, entered date and transcription "
            "side by side. Group by import batch so reviewers can spot repeated habits. "
            "Treat each row as a lead. A New Year's Day swim could easily have an "
            "accurate January date. Ask the volunteers what other shortcuts they used "
            "before you expand the search.",
        ),
        (
            "Good catch on the swim. We actually have one every year. Can you draft "
            "a note for the scanning handbook in two sentences?",
            "Copy any date on the print into Date as written, keeping the original "
            "wording. If you know only the year, enter just the year for sorting and "
            "leave the month and day blank.",
        ),
        (
            "That reminds me of another scanning problem. We get a spreadsheet at "
            "the end of each day. Some scans show up twice because the volunteers "
            "photograph the back of the print when there's writing on it.",
            "How do they name the files? If the two sides share a reference number, "
            "the importer could offer to attach the second image to the same record. "
            "I'd still show both thumbnails before saving. Two scans of the front "
            "could also mean someone spotted a thumb in the corner and tried again.",
        ),
        (
            "Most pairs are BC-0047.jpg and BC-0047-back.jpg. A few of the older "
            "ones have a b on the end. That's risky because some originals were "
            "numbered 12a and 12b in the register.",
            "Use the explicit -back suffix to suggest a pairing. Leave a trailing "
            "letter alone unless the spreadsheet identifies the side. For each "
            "suggestion, display the matching part of the filenames together and "
            "give the reviewer a way to keep two separate records. A scan marked "
            "-back with no matching front should stay visible for review.",
        ),
        (
            "What would you show if the front is already in the collection? "
            "Sometimes the writing only turns up after we take a print out of a frame.",
            "Show the existing print beside the incoming scan, with its accession "
            "number and album. Offer 'Attach as back' when the existing print has "
            "no reverse image. If there's one already, show that too and ask the "
            "reviewer to compare them. Keep the incoming file available until the "
            "reviewer decides whether it's a replacement or a different object.",
        ),
        (
            "I noticed that an import can be submitted twice if I double click "
            "the button. Disabling the button seems easy enough. Is that sufficient?",
            "It helps with double clicks. A slow response can also lead someone to "
            "refresh and submit again after the first request succeeded. Give the "
            "reviewed batch a stable import ID and record it in the same transaction "
            "as the changes. When a repeat arrives, return the earlier result for "
            "that ID. A unique constraint on the ID can settle two requests that "
            "arrive together.",
        ),
        (
            "Wouldn't the same spreadsheet need a second go after we fix "
            "the filenames?",
            "Yes. Give each approved revision of the batch its own ID. Retrying "
            "an unchanged submission keeps the ID. Editing the matches and approving "
            "them again creates a new one. The review screen should still check "
            "which scans are already attached, so an edited batch can include rows "
            "that succeeded on an earlier pass.",
        ),
        (
            "Could you give me sample rows for a screenshot of that review screen? "
            "Use the club numbers. I'll make up some pictures.",
            "Use BC-0047.jpg and BC-0047-back.jpg for a proposed pair. Put "
            "BC-0012a.jpg and BC-0012b.jpg on separate rows as two prints. Add "
            "BC-0063-back.jpg with a link to a print already in the collection, "
            "then BC-0098-back.jpg with the message 'No matching front found'. "
            "That last row gives you a reason to show where the reviewer can "
            "search for a match.",
        ),
        (
            "On to the change reviews. A contributor added a keyboard shortcut for "
            "opening a larger image. Hitting space on a card opens the viewer. I "
            "noticed space now does that while I'm typing in the search box too.",
            "Look for a key handler on the document or the gallery container. If "
            "the card already has a button for opening the viewer, let the browser "
            "handle Space and Enter on that button. That also gives keyboard users "
            "a visible place to land. Check that the card has a useful accessible "
            "name so someone moving through the grid can tell which print will open.",
        ),
        (
            "Each card is a link to the print page. There's a star for favorites "
            "inside it and the new patch listens on the document. I think we have "
            "two problems.",
            "Yes. The document listener can intercept typing anywhere on the page. "
            "The star also puts an interactive control inside a link, which makes it "
            "hard to predict whether activating it will navigate. Put the print link "
            "and the favorite button beside each other in the markup. You can still "
            "position the star over the image with CSS. Give the larger view its own "
            "button if it's meant to open a preview without leaving the grid.",
        ),
        (
            "Could you phrase that as a friendly review? It's their first patch and "
            "they did a nice job on the focus ring.",
            "The new focus ring is easy to follow, even over the darker photos. "
            "I did hit a snag when I searched for 'boat shed'. Pressing Space opened "
            "the viewer halfway through typing. Could we move preview to a button "
            "on the card and drop the document listener? That gives us keyboard "
            "support wherever the button has focus. I also spotted an older issue "
            "with the favorite star inside the print link. I'll take that separately.",
        ),
        (
            "The second patch lets you drag pictures into a new order. The author "
            "stores the position as an integer and shifts the rest by one. What's "
            "a small example where that can go wrong?",
            "Take three prints in order A, B, C with positions 1, 2, 3. Move C to "
            "the front. If positions must be unique within an album, writing 1 onto "
            "C immediately collides with A. Shifting A to 2 first hits B instead. "
            "Ask how the patch handles the intermediate states and what a second "
            "editor sees if they load the album halfway through the move.",
        ),
        (
            "It's SQLite and there's a unique index on album and position. They "
            "start a transaction. Does that take care of it?",
            "A transaction lets the app roll back a failed move and keeps other "
            "readers from seeing the partial reorder under ordinary isolation. The "
            "unique index can still reject an individual update. For the example, "
            "park C at an unused position, move B to 3 and A to 2, then put C at 1. "
            "Check for any constraints on the parking position and make each update "
            "specific to the album.",
        ),
        (
            "What if we have the same print in two albums? The patch updates by "
            "photo ID. I found a launch in both Boats and Parade.",
            "That's a useful reproduction. Put the launch first in Boats and last "
            "in Parade. Move it down one place in Boats and reopen Parade. The order "
            "there should be unchanged. Look for a membership ID in the join table. "
            "If each membership has its own ID, use that to identify the row and "
            "check that it belongs to the album being edited.",
        ),
        (
            "It does have a membership ID. Can you split the feedback into two "
            "short comments? I'll put them beside the relevant lines.",
            "On the row lookup, the launch belongs to both Boats and Parade. Please "
            "select the membership in the album being edited so a move in Boats "
            "leaves Parade alone.\n\n"
            "On the position update, try moving the third print to the front with "
            "the unique index enabled. The new position is still occupied when "
            "the first write lands. Please show how the move keeps positions unique "
            "throughout the transaction.",
        ),
        (
            "I also want to make the feature usable by somebody who can't drag. "
            "The club has a laptop with a trackpad that barely clicks.",
            "Add Move earlier and Move later buttons to the selected card. Keep "
            "focus on that print after each move so a person can repeat the action "
            "without finding it again. Announce the result in a polite status region, "
            "for example 'Launch, position 3 of 12'. For longer albums, a Move to "
            "position field would save someone dozens of clicks.",
        ),
        (
            "I checked the project settings panel again, and the default "
            f"runner is {runner}.",
            f"Thanks. The default runner is {runner}.",
        ),
        (
            "Back to the album. The club wants a page of thumbnails they can print "
            "and pass around at supper. Half the point is getting people to write "
            "names under the faces. What belongs on that page?",
            "Use a short album title and a page number at the top. Give each print "
            "a stable reference number and a couple of blank lines underneath. Keep "
            "the reference attached to its image across page breaks. Include a note "
            "asking people to list names from left to right and mark any guesses. "
            "I'd try six landscape photos on one sheet first and see if the faces "
            "are large enough to recognize across a table.",
        ),
        (
            "The reference is something like BC-0047. Does it need the leading zeros? "
            "The volunteer putting the names in later will use the search box.",
            "Keep BC-0047 exactly as it appears in the gallery. That lets the "
            "volunteer copy it straight into search and keeps the sheet useful if "
            "someone rearranges the album before the next meeting.",
        ),
        (
            "Give me the note for the top of the sheet. Keep it warm and leave room "
            "for the pictures.",
            "Recognize anyone? Write their names under the photo, from left to right. "
            "A question mark beside a name is welcome if you're unsure.",
        ),
    )
    prefix = SYS + HEAD + END + SYS + "Thinking effort level: 0" + END
    return prefix + "".join(USER + user + END + MODEL + reply + END for user, reply in turns)
