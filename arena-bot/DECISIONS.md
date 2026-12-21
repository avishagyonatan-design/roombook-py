# Decisions

Your words, not Claude's. One or two sentences each. In class you explain them without the screen.

## Step 1

### Before you write code: how will your bot choose the room, the hour and the price?
- חדר: בוחר חדר שמתאים לגודל הקבוצה ושיש בו הכי הרבה זמן פנוי באותו היום.
- שעה: מעדיף שעות החל מ־13:00, כדי להימנע מתחרות עם הבוטים של מתן, שמציעים בעיקר בשעות 9:00–12:00.
- מחיר: מציע שליש מהערך של הצורך, בהתאם לכמות הקרדיטים שנותרו לו.

הבוט מגיש עד שתי הצעות ביום, בהתאם לחוק R4, ונותן עדיפות לצורך בעל הערך הגבוה יותר.

### Your prediction: which of your three rules will fail first, and why?
התחזית שלי היא שכלל שעות הפעילות ייכשל ראשון, משום שהבוט מעדיף שעות מאוחרות ועלול להציע הזמנה שמסתיימת לאחר שעות הפעילות המותרות.

### What failed in practice, and what did you change because of it?
בפועל התגלו שתי בעיות:
- הבוט פסל חדרים שהתאימו בדיוק לגודל הקבוצה.
- הבוט הציע שעות מחוץ לשעות הפעילות או שעות שחפפו להזמנות קיימות.

תיקנתי את תנאי התאמת החדר ואת בדיקת זמינות החדר לאורך כל ההזמנה.

### Which bugs did you find in the code you got? For each one: what did you see in the match, and what was the cause?
| הבאג | מה רואים במשחק? | הסיבה |
|---|---|---|
| fits | צורך נשאר ללא הצעה למרות שקיים חדר מתאים. | שימוש ב־`>` במקום ב־`>=`. |
| is_free | הצעות לא חוקיות או הצעות שלא הפכו להזמנות. | הפונקציה לא בדקה את חצי השעה האחרונה של ההזמנה. |

### Score before and after that change (from the check)
| מדד | לפני התיקון | אחרי התיקון |
|---|---|---|
| מקומות ראשונים מתוך 40 משחקים | 25 | 34 |
| ציון ממוצע | 109.9 | 116.6 |
| נקודות צורך בשבוע עמוס (מתוך 100) | 81 | 87 |

הקוד המקורי שקיבלתי השיג אפס מקומות ראשונים וציון ממוצע של 25.

### One thing Claude suggested and you did not accept, and why
Claude בדק גם אפשרות להציע רבע מערך הצורך. למרות שהאפשרות הזאת ניצחה ב־114 מתוך 120 משחקים, הסכמתי להישאר עם שליש מערך הצורך, כדי שהבוט יהיה תחרותי גם מול יריבים שמציעים מחירים גבוהים יותר.

### The three hidden tasks: what do you think they are, and what did you do about them?

**א. אילו חוקים הכיתה יכולה לשנות, מה יקרה לבוט ומה עשיתי לגבי זה?**

- T9 – מספר הסבבים: שינוי משישה לארבעה סבבים עלול להשפיע על חלוקת הקרדיטים ועל כמות הצרכים שהבוט יספיק לכסות.
- T10 – משך ההזמנה: שינוי הדרישה לאורך הזמנה מדויק עלול לגרום לכך שהזמנה ארוכה מהנדרש לא תכסה את הצורך.
- T6 – ערך הקרדיטים שנותרו: שינוי ערך הקרדיטים בסוף המשחק עשוי להשפיע על כדאיות ההצעות ועל אסטרטגיית התמחור.

מה עשיתי: בבדיקות של מתן הבוט נשאר חוקי גם עם ארבעה ימים, דרישה לאורך מדויק ותקציב קטן.

**ב. מה בניתי שעובד רק נגד שלושת הבוטים, ומה עשיתי לגבי זה?**

בניתי העדפה לשעות החל מ־13:00, מכיוון ששלושת הבוטים של מתן מעדיפים שעות בין 9:00 ל־12:00. מול בוטים אחרים שמעדיפים את שעות אחר הצהריים, היתרון הזה עלול להיעלם.

מה עשיתי: עדיין לא שיניתי את האסטרטגיה הזאת. זה מיועד לשלב 2.

**ג. מה שחקנים אחרים יכולים לדעת עליי, ומה עשיתי לגבי זה?**

לפי חוק T3, ברירת המחדל היא שההצעות הזוכות מתפרסמות לאחר ההכרעה. לכן שחקנים אחרים יכולים ללמוד מההצעות הזוכות שלי אילו שעות אני מעדיפה, אילו חדרים אני בוחרת ובאילו מחירים אני זוכה, ולהתאים את האסטרטגיה שלהם בהתאם.

## Step 2

### Which step 1 decision stopped working against the crowd, and why?

### When does your bot accept an offer? Write it as a rule, without code.

### One criterion in your strategy.md that Claude understood differently from you. What did you change?

### The three hidden tasks: what do you think they are, and what did you do about them?

## Step 3

### Which fault did your first tests miss, and why?

### One comment you got in the review, and what you did with it

### What in your bot would you not trust in the tournament?

### The three hidden tasks: what do you think they are, and what did you do about them?
