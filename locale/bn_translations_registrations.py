"""
Bangla for registration events: the form builder (control room), the public registration form,
review emails and the sign-up password hint. Merged into TR by `fill_translations`. Keys must
match the English text exactly.
"""

TR = {
    # --- sign-up
    "At least 8 characters, not all numbers, and not a common password.":
        "অন্তত ৮ অক্ষর, শুধু সংখ্যা নয়, আর খুব প্রচলিত পাসওয়ার্ড নয়।",

    # --- event: how people join
    "web address": "ওয়েব ঠিকানা",
    "Made from the English title as you type. Leave it empty and it is filled in when you save.":
        "ইংরেজি শিরোনাম লিখতে লিখতেই তৈরি হয়। খালি রাখলে সেভ করার সময় নিজে থেকে বসে যাবে।",
    "how people join": "অংশগ্রহণের ধরন",
    "Sell tickets": "টিকিট বিক্রি",
    "Registration form": "রেজিস্ট্রেশন ফর্ম",
    "registration form": "রেজিস্ট্রেশন ফর্ম",
    "Registration form: people answer your questions (and pay, if their option has a price) to get their pass. Build the form on the Registration tab.":
        "রেজিস্ট্রেশন ফর্ম: অংশগ্রহণকারীরা আপনার প্রশ্নের উত্তর দিয়ে (আর অপশনের দাম থাকলে পেমেন্ট করে) পাস পান। ফর্মটি রেজিস্ট্রেশন ট্যাবে তৈরি করুন।",
    "review each registration first": "প্রতিটি রেজিস্ট্রেশন আগে যাচাই করুন",
    "Off: people are confirmed as soon as they register (and pay). On: registrations wait for approval in Registrations; the pass, or the request to pay, is emailed when you approve.":
        "বন্ধ: রেজিস্ট্রেশন (ও পেমেন্ট) করার সঙ্গে সঙ্গে নিশ্চিত। চালু: রেজিস্ট্রেশনগুলো অনুমোদনের অপেক্ষায় থাকে; আপনি অনুমোদন দিলে পাস বা পেমেন্টের লিংক ইমেইলে যায়।",
    "register button text": "রেজিস্টার বাটনের লেখা",
    "Optional, e.g. “Apply now”. Empty: “Register now”.": "ঐচ্ছিক, যেমন “এখনই আবেদন করুন”। খালি রাখলে: “এখনই রেজিস্টার করুন”।",
    "Register now": "এখনই রেজিস্টার করুন",
    "Register": "রেজিস্টার",
    "Registration": "রেজিস্ট্রেশন",
    "Registrations": "রেজিস্ট্রেশন",
    "People can't register yet: add at least one option on the Ticket types tab (for example “Participant”, price 0, with the number of places).":
        "এখনো কেউ রেজিস্টার করতে পারবেন না: টিকিটের ধরন ট্যাবে অন্তত একটি অপশন যোগ করুন (যেমন “অংশগ্রহণকারী”, দাম ০, আসনসংখ্যা সহ)।",

    # --- registration record
    "reference": "রেফারেন্স",
    "Reference": "রেফারেন্স",
    "status": "অবস্থা",
    "answers": "উত্তর",
    "Answers": "উত্তর",
    "option": "অপশন",
    "Option": "অপশন",
    "account": "অ্যাকাউন্ট",
    "registration": "রেজিস্ট্রেশন",
    "registrations": "রেজিস্ট্রেশন",
    "Registered at": "রেজিস্ট্রেশনের সময়",
    "Registered": "রেজিস্টার্ড",
    "Payment": "পেমেন্ট",
    "Review": "যাচাই",
    "note to the person": "অংশগ্রহণকারীর জন্য বার্তা",
    "Optional. Included in the email when you reject (or approve) this registration.":
        "ঐচ্ছিক। রেজিস্ট্রেশনটি বাতিল (বা অনুমোদন) করলে ইমেইলে এই বার্তা যাবে।",
    "reviewed": "যাচাইয়ের সময়",
    "reviewed by": "যাচাই করেছেন",
    "Waiting for review": "যাচাইয়ের অপেক্ষায়",
    "Confirmed": "নিশ্চিত",
    "Not approved": "অনুমোদিত হয়নি",

    # --- control room: registrations list
    "No answers to the event's own questions.": "ইভেন্টের নিজস্ব প্রশ্নের কোনো উত্তর নেই।",
    "Save and approve": "সেভ করে অনুমোদন দিন",
    "Save and reject": "সেভ করে বাতিল করুন",
    "Approve selected": "বাছাই করাগুলো অনুমোদন দিন",
    "Reject selected": "বাছাই করাগুলো বাতিল করুন",
    "View as the person sees it": "অংশগ্রহণকারী যেভাবে দেখেন",
    "Export answers to CSV (opens in Excel)": "উত্তরগুলো CSV-তে এক্সপোর্ট করুন (এক্সেলে খোলে)",
    "Nothing to approve: only registrations waiting for review can be approved.":
        "অনুমোদনের কিছু নেই: শুধু যাচাইয়ের অপেক্ষায় থাকা রেজিস্ট্রেশন অনুমোদন দেওয়া যায়।",
    "Nothing to reject. Confirmed (paid) registrations are cancelled by refunding their order.":
        "বাতিলের কিছু নেই। নিশ্চিত (পেমেন্ট করা) রেজিস্ট্রেশন বাতিল করতে হলে অর্ডারটি রিফান্ড করুন।",
    "%(n)s registration(s) approved. Free ones got their pass; paid ones were emailed a link to pay.":
        "%(n)sটি রেজিস্ট্রেশন অনুমোদিত। ফ্রি অপশনের পাস চলে গেছে; পেইড অপশনে পেমেন্টের লিংক ইমেইল করা হয়েছে।",
    "%(n)s registration(s) rejected and emailed.": "%(n)sটি রেজিস্ট্রেশন বাতিল করে ইমেইলে জানানো হয়েছে।",

    # --- question types and checks
    "Short answer": "সংক্ষিপ্ত উত্তর",
    "Paragraph": "অনুচ্ছেদ",
    "Multiple choice": "একটি বেছে নিন",
    "Checkboxes": "চেকবক্স",
    "Dropdown": "ড্রপডাউন",
    "Time": "সময়",
    "Linear scale": "রেটিং স্কেল",
    "File upload": "ফাইল আপলোড",
    "Title and description": "শিরোনাম ও বিবরণ",
    "Any text": "যেকোনো লেখা",
    "Number": "সংখ্যা",
    "Link (URL)": "লিংক (URL)",
    "Please fill in your “Other” answer.": "আপনার “অন্যান্য” উত্তরটি লিখুন।",
    "Choose from the options given.": "দেওয়া অপশনগুলো থেকে বেছে নিন।",
    "Choose a value on the scale.": "স্কেল থেকে একটি মান বেছে নিন।",
    "Enter a number.": "একটি সংখ্যা লিখুন।",
    "This question is required.": "এই প্রশ্নের উত্তর দেওয়া আবশ্যক।",
    "Enter a valid date.": "সঠিক তারিখ দিন।",
    "Enter a valid time.": "সঠিক সময় দিন।",
    "Enter a valid link, e.g. https://example.com": "সঠিক লিংক দিন, যেমন https://example.com",
    "Question %(n)s has no question text.": "%(n)s নম্বর প্রশ্নে প্রশ্নের লেখা নেই।",
    "Question %(n)s (“%(q)s”) needs at least one option.": "%(n)s নম্বর প্রশ্নে (“%(q)s”) অন্তত একটি অপশন লাগবে।",
    "Other": "অন্যান্য",
    "Other:": "অন্যান্য:",

    # --- submitting
    "Choose one of this event's options.": "এই ইভেন্টের একটি অপশন বেছে নিন।",
    "You have already registered for “%(name)s”.": "আপনি “%(name)s”-এর জন্য আগেই রেজিস্টার করেছেন।",
    "“%(name)s” is full or closed.": "“%(name)s” পূর্ণ হয়ে গেছে বা বন্ধ।",
    "This registration doesn't need a payment.": "এই রেজিস্ট্রেশনের জন্য পেমেন্ট লাগবে না।",
    "This field is required.": "এই ঘরটি পূরণ করা আবশ্যক।",
    "Registration for this event isn't open.": "এই ইভেন্টের রেজিস্ট্রেশন এখন খোলা নেই।",
    "Choose an option.": "একটি অপশন বেছে নিন।",
    "Every option is full.": "সব অপশন পূর্ণ হয়ে গেছে।",
    "Enter a valid email address.": "সঠিক ইমেইল ঠিকানা দিন।",

    # --- emails
    "We received your registration for %(event)s": "%(event)s-এর জন্য আপনার রেজিস্ট্রেশন পেয়েছি",
    "You're approved for %(event)s: complete your registration": "%(event)s-এ আপনি অনুমোদিত: রেজিস্ট্রেশন সম্পন্ন করুন",
    "Your registration for %(event)s": "%(event)s-এ আপনার রেজিস্ট্রেশন",
    "Registration received": "রেজিস্ট্রেশন পেয়েছি",
    "About your registration": "আপনার রেজিস্ট্রেশন সম্পর্কে",
    "Hi %(name)s, thanks for registering. The organizer reviews every registration, and we'll email you again as soon as yours is approved.":
        "প্রিয় %(name)s, রেজিস্টার করার জন্য ধন্যবাদ। আয়োজক প্রতিটি রেজিস্ট্রেশন যাচাই করেন; আপনারটি অনুমোদিত হলেই আবার ইমেইল করব।",
    "Hi %(name)s, good news: your registration is approved. Pay now to confirm your place and get your pass.":
        "প্রিয় %(name)s, সুখবর: আপনার রেজিস্ট্রেশন অনুমোদিত হয়েছে। জায়গা নিশ্চিত করতে আর পাস পেতে এখনই পেমেন্ট করুন।",
    "Hi %(name)s, we're sorry: your registration wasn't approved this time.":
        "প্রিয় %(name)s, দুঃখিত: এবার আপনার রেজিস্ট্রেশন অনুমোদিত হয়নি।",
    "Pay and get my pass": "পেমেন্ট করে পাস নিন",
    "View my registration": "আমার রেজিস্ট্রেশন দেখুন",
    "YOUR ANSWERS": "আপনার উত্তর",

    # --- account and order pages
    "Your registration": "আপনার রেজিস্ট্রেশন",
    "See your answers": "আপনার উত্তর দেখুন",
    "You're registered!": "আপনার রেজিস্ট্রেশন সম্পন্ন!",
    "You're registered": "রেজিস্ট্রেশন সম্পন্ন",
    'Your pass is on its way to <strong class="text-text">%(email)s</strong>, and always in your account.':
        'আপনার পাস <strong class="text-text">%(email)s</strong>-এ পাঠানো হচ্ছে, আর সবসময় আপনার অ্যাকাউন্টে থাকবে।',
    "Show my pass": "আমার পাস দেখুন",
    "Registration sent": "রেজিস্ট্রেশন পাঠানো হয়েছে",
    'The organizer will review your registration. We\'ll email <strong class="text-text">%(email)s</strong> as soon as it\'s approved.':
        'আয়োজক আপনার রেজিস্ট্রেশন যাচাই করবেন। অনুমোদিত হলেই <strong class="text-text">%(email)s</strong>-এ ইমেইল করব।',
    "You'll pay after approval.": "অনুমোদনের পরে পেমেন্ট করবেন।",
    "You're approved!": "আপনি অনুমোদিত!",
    "Pay to confirm your place and get your pass.": "জায়গা নিশ্চিত করতে আর পাস পেতে পেমেন্ট করুন।",
    "Continue to payment": "পেমেন্টে যান",
    "Your registration wasn't approved": "আপনার রেজিস্ট্রেশন অনুমোদিত হয়নি",
    "This registration was cancelled": "এই রেজিস্ট্রেশন বাতিল হয়েছে",
    "Your answers": "আপনার উত্তর",

    # --- the registration form
    'Signed in as <span class="font-medium text-text">%(email)s</span>':
        '<span class="font-medium text-text">%(email)s</span> হিসেবে সাইন ইন করা',
    "Required": "আবশ্যক",
    "required": "আবশ্যক",
    "Preview: this event is a draft, so the form can't be sent yet.": "প্রিভিউ: ইভেন্টটি এখনো খসড়া, তাই ফর্মটি এখন পাঠানো যাবে না।",
    "You've already registered": "আপনি আগেই রেজিস্টার করেছেন",
    "Files have to be chosen again after a correction.": "সংশোধনের পরে ফাইলগুলো আবার বেছে দিতে হবে।",
    "Choose your option": "আপনার অপশন বেছে নিন",
    "Full": "পূর্ণ",
    "Closed": "বন্ধ",
    "Your pass and updates are sent here, and stay in your account.": "আপনার পাস ও আপডেট এখানে পাঠানো হবে, আর অ্যাকাউন্টেও থাকবে।",
    "The organizer reviews every registration. You'll get an email once it's approved.":
        "আয়োজক প্রতিটি রেজিস্ট্রেশন যাচাই করেন। অনুমোদিত হলে আপনি ইমেইল পাবেন।",
    "The organizer reviews every registration. Once it's approved, you'll get an email with a link to pay.":
        "আয়োজক প্রতিটি রেজিস্ট্রেশন যাচাই করেন। অনুমোদিত হলে পেমেন্টের লিংকসহ ইমেইল পাবেন।",
    "Submit registration": "রেজিস্ট্রেশন জমা দিন",
    "Register and pay": "রেজিস্টার করে পেমেন্ট করুন",
    "Sending…": "পাঠানো হচ্ছে…",
    "Registration opens soon": "রেজিস্ট্রেশন শীঘ্রই শুরু হবে",
    "Registration opens in": "রেজিস্ট্রেশন শুরু হতে বাকি",
    "Registration is full": "রেজিস্ট্রেশন পূর্ণ হয়ে গেছে",
    "Registration is closed": "রেজিস্ট্রেশন বন্ধ",
    "Open now": "এখন খোলা",
    "The organizer reviews each registration": "আয়োজক প্রতিটি রেজিস্ট্রেশন যাচাই করেন",
    "Takes a minute · Instant QR pass": "এক মিনিটেই শেষ · সঙ্গে সঙ্গে QR পাস",
    "Choose": "বেছে নিন",
    "Add file": "ফাইল যোগ করুন",
    "PDF or image (JPG, PNG, WebP), up to %(mb)s MB": "PDF বা ছবি (JPG, PNG, WebP), সর্বোচ্চ %(mb)s MB",
    "PDF, up to %(mb)s MB": "PDF, সর্বোচ্চ %(mb)s MB",
    "Image (JPG, PNG, WebP), up to %(mb)s MB": "ছবি (JPG, PNG, WebP), সর্বোচ্চ %(mb)s MB",

    # --- the form builder (control room)
    "Form title": "ফর্মের শিরোনাম",
    "Form description": "ফর্মের বিবরণ",
    "Question": "প্রশ্ন",
    "Untitled question": "শিরোনামহীন প্রশ্ন",
    "Description (optional)": "বিবরণ (ঐচ্ছিক)",
    "Title": "শিরোনাম",
    "Add option": "অপশন যোগ করুন",
    "or": "অথবা",
    "add “Other”": "“অন্যান্য” যোগ করুন",
    "Other…": "অন্যান্য…",
    "Delete": "মুছুন",
    "Move up": "উপরে নিন",
    "Move down": "নিচে নিন",
    "Drag to move": "টেনে সরান",
    "Add question": "প্রশ্ন যোগ করুন",
    "Add title and description": "শিরোনাম ও বিবরণ যোগ করুন",
    "Common questions": "প্রচলিত প্রশ্ন",
    "Question deleted.": "প্রশ্নটি মুছে ফেলা হয়েছে।",
    "Undo": "ফিরিয়ে আনুন",
    "Short answer text": "সংক্ষিপ্ত উত্তরের ঘর",
    "Long answer text": "বড় উত্তরের ঘর",
    "Answer must be": "উত্তর হতে হবে",
    "to": "থেকে",
    "Label (optional)": "লেবেল (ঐচ্ছিক)",
    "Allow": "অনুমতি",
    "Images (JPG, PNG, WebP)": "ছবি (JPG, PNG, WebP)",
    "Maximum size": "সর্বোচ্চ আকার",
    "Day, month, year": "দিন, মাস, বছর",
    "Ask": "জিজ্ঞেস করুন",
    "Everyone": "সবাইকে",
    "Only for: %s": "শুধু: %s",
    "Save the event once to ask some questions only for certain options.": "কিছু প্রশ্ন শুধু নির্দিষ্ট অপশনের জন্য রাখতে ইভেন্টটি একবার সেভ করুন।",
    "Options are this event's ticket types: each has its own price and number of places.":
        "অপশন মানে এই ইভেন্টের টিকিটের ধরন: প্রতিটির নিজস্ব দাম ও আসনসংখ্যা আছে।",
    "Always asked": "সবসময় জিজ্ঞেস করা হয়",
    "Filled in from the person's account. Their pass and updates go to this email.":
        "অংশগ্রহণকারীর অ্যাকাউন্ট থেকে পূরণ হয়। পাস ও আপডেট এই ইমেইলে যায়।",
    "No questions yet. Add your own, or start from a common one.": "এখনো কোনো প্রশ্ন নেই। নিজের প্রশ্ন যোগ করুন, অথবা প্রচলিত একটি দিয়ে শুরু করুন।",
    "1 question": "১টি প্রশ্ন",
    "%s questions": "%sটি প্রশ্ন",
    "Typing the Bangla version. Anything left empty shows the English text to visitors.":
        "বাংলা সংস্করণ লিখছেন। যা খালি থাকবে, দর্শকেরা সেখানে ইংরেজি লেখাটি দেখবেন।",
    "Open the form": "ফর্মটি খুলুন",
    "Shows the last saved version.": "সবশেষ সেভ করা সংস্করণ দেখায়।",
    "This event sells tickets, so this form isn't shown. To use it, set “How people join” to “Registration form” on the Basics tab.":
        "এই ইভেন্টে টিকিট বিক্রি হয়, তাই ফর্মটি দেখানো হচ্ছে না। ব্যবহার করতে মূল তথ্য ট্যাবে “অংশগ্রহণের ধরন” থেকে “রেজিস্ট্রেশন ফর্ম” বেছে নিন।",
    "Use the registration form": "রেজিস্ট্রেশন ফর্ম ব্যবহার করুন",
    "Add the question text.": "প্রশ্নের লেখা যোগ করুন।",
    "Add at least one option.": "অন্তত একটি অপশন যোগ করুন।",
}

PLURALS = {
    "Please check the answer marked below.": "নিচে চিহ্নিত %(n)sটি উত্তর আরেকবার দেখুন।",
}
