import streamlit as st
import json
import random
import string
from pathlib import Path
from datetime import datetime, timedelta
from dataclasses import dataclass, asdict
from typing import List, Optional, Dict
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go



# ================== DATA MODELS ==================
@dataclass
class Book:
    id: str
    title: str
    author: str
    isbn: str
    category: str
    total_copies: int
    available_copies: int
    added_on: str
    publisher: str = ""
    year: int = 0
    description: str = ""
    cover_url: str = ""
    rating: float = 0.0
    total_borrows: int = 0

@dataclass
class Member:
    id: str
    name: str
    email: str
    phone: str
    membership_type: str
    join_date: str
    status: str = "active"
    borrowed: List[Dict] = None
    fine_amount: float = 0.0
    
    def __post_init__(self):
        if self.borrowed is None:
            self.borrowed = []

@dataclass
class Transaction:
    id: str
    member_id: str
    book_id: str
    action: str  # borrow/return
    date: str
    due_date: str = ""
    return_date: str = ""
    fine: float = 0.0

# ================== LIBRARY CLASS ==================
class Library:
    database = "library_advanced.json"
    data = {
        "books": [],
        "members": [],
        "transactions": [],
        "settings": {
            "borrow_days": 14,
            "fine_per_day": 1.0,
            "max_books_per_member": 5
        }
    }
    
    # Load data on startup
    if Path(database).exists():
        with open(database, "r") as f:
            content = f.read().strip()
            if content:
                data = json.loads(content)
    else:
        with open(database, "w") as f:
            json.dump(data, f, indent=4)
    
    @staticmethod
    def gen_id(prefix="B"):
        timestamp = datetime.now().strftime("%y%m%d")
        random_part = "".join(random.choices(string.ascii_uppercase + string.digits, k=4))
        return f"{prefix}-{timestamp}-{random_part}"
    
    @classmethod
    def save_data(cls):
        with open(cls.database, "w") as f:
            json.dump(cls.data, f, indent=4)
    
    @classmethod
    def add_book(cls, title, author, isbn, category, copies, publisher="", year=0, description=""):
        book = Book(
            id=cls.gen_id("BK"),
            title=title,
            author=author,
            isbn=isbn,
            category=category,
            total_copies=copies,
            available_copies=copies,
            added_on=datetime.now().strftime("%Y-%m-%d"),
            publisher=publisher,
            year=year,
            description=description,
            total_borrows=0
        )
        cls.data["books"].append(asdict(book))
        cls.save_data()
        return book.id
    
    @classmethod
    def add_member(cls, name, email, phone, membership_type):
        member = Member(
            id=cls.gen_id("MB"),
            name=name,
            email=email,
            phone=phone,
            membership_type=membership_type,
            join_date=datetime.now().strftime("%Y-%m-%d"),
            status="active"
        )
        cls.data["members"].append(asdict(member))
        cls.save_data()
        return member.id
    
    @classmethod
    def borrow_book(cls, member_id, book_id):
        member = next((m for m in cls.data["members"] if m["id"] == member_id), None)
        book = next((b for b in cls.data["books"] if b["id"] == book_id), None)
        
        if not member or not book:
            return False, "Member or book not found"
        
        if member["status"] != "active":
            return False, "Member account is not active"
        
        if book["available_copies"] <= 0:
            return False, "No copies available"
        
        if len(member["borrowed"]) >= cls.data["settings"]["max_books_per_member"]:
            return False, f"Maximum {cls.data['settings']['max_books_per_member']} books limit reached"
        
        borrow_date = datetime.now()
        due_date = borrow_date + timedelta(days=cls.data["settings"]["borrow_days"])
        
        # Update member's borrowed list
        member["borrowed"].append({
            "book_id": book["id"],
            "title": book["title"],
            "borrow_date": borrow_date.strftime("%Y-%m-%d"),
            "due_date": due_date.strftime("%Y-%m-%d"),
            "status": "borrowed"
        })
        
        # Update book availability
        book["available_copies"] -= 1
        book["total_borrows"] += 1
        
        # Create transaction
        transaction = Transaction(
            id=cls.gen_id("TXN"),
            member_id=member_id,
            book_id=book_id,
            action="borrow",
            date=borrow_date.strftime("%Y-%m-%d"),
            due_date=due_date.strftime("%Y-%m-%d")
        )
        cls.data["transactions"].append(asdict(transaction))
        
        cls.save_data()
        return True, "Book borrowed successfully"
    
    @classmethod
    def return_book(cls, member_id, book_id):
        member = next((m for m in cls.data["members"] if m["id"] == member_id), None)
        book = next((b for b in cls.data["books"] if b["id"] == book_id), None)
        
        if not member or not book:
            return False, "Member or book not found", 0
        
        borrowed_book = next((b for b in member["borrowed"] if b["book_id"] == book_id), None)
        if not borrowed_book:
            return False, "Book not borrowed by this member", 0
        
        return_date = datetime.now()
        due_date = datetime.strptime(borrowed_book["due_date"], "%Y-%m-%d")
        
        # Calculate fine
        fine = 0
        if return_date > due_date:
            days_late = (return_date - due_date).days
            fine = days_late * cls.data["settings"]["fine_per_day"]
            member["fine_amount"] += fine
        
        # Update member's borrowed list
        member["borrowed"].remove(borrowed_book)
        
        # Update book availability
        book["available_copies"] += 1
        
        # Create return transaction
        transaction = Transaction(
            id=cls.gen_id("TXN"),
            member_id=member_id,
            book_id=book_id,
            action="return",
            date=return_date.strftime("%Y-%m-%d"),
            return_date=return_date.strftime("%Y-%m-%d"),
            fine=fine
        )
        cls.data["transactions"].append(asdict(transaction))
        
        cls.save_data()
        return True, "Book returned successfully", fine
    
    @classmethod
    def search_books(cls, query, category=None):
        results = []
        query_lower = query.lower()
        
        for book in cls.data["books"]:
            if (query_lower in book["title"].lower() or 
                query_lower in book["author"].lower() or 
                query_lower in book.get("isbn", "").lower()):
                if category is None or book["category"] == category:
                    results.append(book)
        
        return results
    
    @classmethod
    def get_overdue_books(cls):
        overdue = []
        today = datetime.now()
        
        for member in cls.data["members"]:
            for borrowed in member["borrowed"]:
                due_date = datetime.strptime(borrowed["due_date"], "%Y-%m-%d")
                if today > due_date:
                    days_overdue = (today - due_date).days
                    overdue.append({
                        "member_id": member["id"],
                        "member_name": member["name"],
                        "book_id": borrowed["book_id"],
                        "book_title": borrowed["title"],
                        "due_date": borrowed["due_date"],
                        "days_overdue": days_overdue,
                        "fine": days_overdue * cls.data["settings"]["fine_per_day"]
                    })
        
        return overdue
    
    @classmethod
    def get_statistics(cls):
        total_books = sum(b["total_copies"] for b in cls.data["books"])
        available_books = sum(b["available_copies"] for b in cls.data["books"])
        borrowed_books = total_books - available_books
        total_members = len(cls.data["members"])
        active_members = len([m for m in cls.data["members"] if m["status"] == "active"])
        total_transactions = len(cls.data["transactions"])
        total_fines = sum(m["fine_amount"] for m in cls.data["members"])
        
        return {
            "total_books": total_books,
            "unique_titles": len(cls.data["books"]),
            "available_books": available_books,
            "borrowed_books": borrowed_books,
            "total_members": total_members,
            "active_members": active_members,
            "total_transactions": total_transactions,
            "total_fines": total_fines
        }

# ================== STREAMLIT UI ==================
st.set_page_config(
    page_title="Advanced Library Management System",
    page_icon="📚",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Custom CSS
st.markdown("""
    <style>
    .main-header {
        font-size: 2.5rem;
        font-weight: bold;
        color: #1f77b4;
        text-align: center;
        margin-bottom: 2rem;
    }
    .metric-card {
        background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
        padding: 1.5rem;
        border-radius: 10px;
        color: white;
        text-align: center;
    }
    .stButton>button {
        width: 100%;
        border-radius: 5px;
        height: 3rem;
        font-weight: bold;
    }
    </style>
""", unsafe_allow_html=True)

# Sidebar
with st.sidebar:
    st.image("https://img.icons8.com/clouds/200/library.png", width=150)
    st.markdown("### 📚 Navigation")
    
    menu = st.radio(
        "",
        [
            "🏠 Dashboard",
            "📖 Books",
            "👥 Members",
            "🔄 Transactions",
            "📊 Reports & Analytics",
            "⚙️ Settings"
        ]
    )
    
    st.markdown("---")
    st.markdown("### 📅 Quick Info")
    st.info(f"**Today:** {datetime.now().strftime('%B %d, %Y')}")
    
    overdue_count = len(Library.get_overdue_books())
    if overdue_count > 0:
        st.warning(f"⚠️ {overdue_count} overdue books")

# ================== DASHBOARD ==================
if menu == "🏠 Dashboard":
    st.markdown('<h1 class="main-header">📚 Library Management System</h1>', unsafe_allow_html=True)
    
    stats = Library.get_statistics()
    
    # Metrics row
    col1, col2, col3, col4 = st.columns(4)
    
    with col1:
        st.metric("📚 Total Books", stats["total_books"])
        st.metric("📖 Unique Titles", stats["unique_titles"])
    
    with col2:
        st.metric("✅ Available", stats["available_books"])
        st.metric("📤 Borrowed", stats["borrowed_books"])
    
    with col3:
        st.metric("👥 Total Members", stats["total_members"])
        st.metric("✓ Active Members", stats["active_members"])
    
    with col4:
        st.metric("🔄 Transactions", stats["total_transactions"])
        st.metric("💰 Total Fines", f"${stats['total_fines']:.2f}")
    
    st.markdown("---")
    
    # Charts
    col1, col2 = st.columns(2)
    
    with col1:
        st.subheader("📊 Books by Category")
        if Library.data["books"]:
            category_counts = {}
            for book in Library.data["books"]:
                cat = book["category"]
                category_counts[cat] = category_counts.get(cat, 0) + book["total_copies"]
            
            fig = px.pie(
                values=list(category_counts.values()),
                names=list(category_counts.keys()),
                hole=0.4,
                color_discrete_sequence=px.colors.qualitative.Set3
            )
            st.plotly_chart(fig, use_container_width=True)
        else:
            st.info("No books in library")
    
    with col2:
        st.subheader("📈 Recent Transactions")
        if Library.data["transactions"]:
            recent = Library.data["transactions"][-10:]
            action_counts = {"borrow": 0, "return": 0}
            for txn in recent:
                action_counts[txn["action"]] += 1
            
            fig = go.Figure(data=[
                go.Bar(name="Borrowed", x=["Transactions"], y=[action_counts["borrow"]], marker_color='#3498db'),
                go.Bar(name="Returned", x=["Transactions"], y=[action_counts["return"]], marker_color='#2ecc71')
            ])
            fig.update_layout(barmode='group', height=300)
            st.plotly_chart(fig, use_container_width=True)
        else:
            st.info("No transactions yet")
    
    # Overdue books alert
    st.markdown("---")
    st.subheader("⚠️ Overdue Books")
    overdue = Library.get_overdue_books()
    if overdue:
        df_overdue = pd.DataFrame(overdue)
        st.dataframe(df_overdue, use_container_width=True)
    else:
        st.success("✅ No overdue books!")

# ================== BOOKS ==================
elif menu == "📖 Books":
    st.header("📖 Books Management")
    
    tab1, tab2, tab3 = st.tabs(["➕ Add Book", "📋 View Books", "🔍 Search Books"])
    
    with tab1:
        st.subheader("Add New Book")
        col1, col2 = st.columns(2)
        
        with col1:
            title = st.text_input("📕 Book Title*")
            author = st.text_input("✍️ Author Name*")
            isbn = st.text_input("🔢 ISBN")
            category = st.selectbox("📚 Category*", 
                ["Fiction", "Non-Fiction", "Science", "Technology", "History", 
                 "Biography", "Children", "Romance", "Mystery", "Other"])
        
        with col2:
            copies = st.number_input("📊 Total Copies*", min_value=1, step=1)
            publisher = st.text_input("🏢 Publisher")
            year = st.number_input("📅 Publication Year", min_value=1800, max_value=2024, step=1)
        
        description = st.text_area("📝 Description")
        
        if st.button("✅ Add Book", type="primary"):
            if title and author and category:
                book_id = Library.add_book(title, author, isbn, category, copies, publisher, year, description)
                st.success(f"✅ Book added successfully! ID: {book_id}")
                st.balloons()
            else:
                st.error("Please fill all required fields marked with *")
    
    with tab2:
        st.subheader("All Books")
        
        if Library.data["books"]:
            # Filters
            col1, col2, col3 = st.columns(3)
            with col1:
                filter_category = st.selectbox("Filter by Category", ["All"] + list(set(b["category"] for b in Library.data["books"])))
            with col2:
                filter_availability = st.selectbox("Availability", ["All", "Available", "Borrowed Out"])
            with col3:
                sort_by = st.selectbox("Sort By", ["Title", "Author", "Recently Added", "Most Borrowed"])
            
            # Filter books
            filtered_books = Library.data["books"].copy()
            
            if filter_category != "All":
                filtered_books = [b for b in filtered_books if b["category"] == filter_category]
            
            if filter_availability == "Available":
                filtered_books = [b for b in filtered_books if b["available_copies"] > 0]
            elif filter_availability == "Borrowed Out":
                filtered_books = [b for b in filtered_books if b["available_copies"] == 0]
            
            # Sort books
            if sort_by == "Title":
                filtered_books.sort(key=lambda x: x["title"])
            elif sort_by == "Author":
                filtered_books.sort(key=lambda x: x["author"])
            elif sort_by == "Recently Added":
                filtered_books.sort(key=lambda x: x["added_on"], reverse=True)
            elif sort_by == "Most Borrowed":
                filtered_books.sort(key=lambda x: x.get("total_borrows", 0), reverse=True)
            
            # Display books
            for book in filtered_books:
                with st.expander(f"📖 {book['title']} by {book['author']}"):
                    col1, col2 = st.columns([2, 1])
                    
                    with col1:
                        st.write(f"**Book ID:** {book['id']}")
                        st.write(f"**ISBN:** {book.get('isbn', 'N/A')}")
                        st.write(f"**Category:** {book['category']}")
                        st.write(f"**Publisher:** {book.get('publisher', 'N/A')}")
                        st.write(f"**Year:** {book.get('year', 'N/A')}")
                        if book.get('description'):
                            st.write(f"**Description:** {book['description']}")
                    
                    with col2:
                        st.metric("Total Copies", book['total_copies'])
                        st.metric("Available", book['available_copies'])
                        st.metric("Times Borrowed", book.get('total_borrows', 0))
                        
                        availability_pct = (book['available_copies'] / book['total_copies']) * 100
                        if availability_pct > 50:
                            st.success(f"✅ {availability_pct:.0f}% Available")
                        elif availability_pct > 0:
                            st.warning(f"⚠️ {availability_pct:.0f}% Available")
                        else:
                            st.error("❌ All Borrowed")
        else:
            st.info("No books in the library yet. Add some books to get started!")
    
    with tab3:
        st.subheader("Search Books")
        
        col1, col2 = st.columns([3, 1])
        with col1:
            search_query = st.text_input("🔍 Search by title, author, or ISBN")
        with col2:
            search_category = st.selectbox("Category", ["All"] + list(set(b["category"] for b in Library.data["books"])))
        
        if search_query:
            results = Library.search_books(
                search_query, 
                None if search_category == "All" else search_category
            )
            
            st.write(f"Found {len(results)} result(s)")
            
            for book in results:
                st.markdown(f"""
                **{book['title']}** by {book['author']}  
                ID: `{book['id']}` | Category: {book['category']} | Available: {book['available_copies']}/{book['total_copies']}
                """)
                st.markdown("---")

# ================== MEMBERS ==================
elif menu == "👥 Members":
    st.header("👥 Members Management")
    
    tab1, tab2 = st.tabs(["➕ Add Member", "📋 View Members"])
    
    with tab1:
        st.subheader("Register New Member")
        
        col1, col2 = st.columns(2)
        
        with col1:
            name = st.text_input("👤 Full Name*")
            email = st.text_input("📧 Email Address*")
        
        with col2:
            phone = st.text_input("📱 Phone Number*")
            membership_type = st.selectbox("💳 Membership Type*", 
                ["Standard", "Premium", "Student", "Faculty"])
        
        if st.button("✅ Register Member", type="primary"):
            if name and email and phone:
                member_id = Library.add_member(name, email, phone, membership_type)
                st.success(f"✅ Member registered successfully! ID: {member_id}")
                st.balloons()
            else:
                st.error("Please fill all required fields")
    
    with tab2:
        st.subheader("All Members")
        
        if Library.data["members"]:
            # Filters
            col1, col2 = st.columns(2)
            with col1:
                filter_type = st.selectbox("Filter by Membership", 
                    ["All"] + list(set(m["membership_type"] for m in Library.data["members"])))
            with col2:
                filter_status = st.selectbox("Status", ["All", "Active", "Inactive"])
            
            # Filter members
            filtered_members = Library.data["members"].copy()
            
            if filter_type != "All":
                filtered_members = [m for m in filtered_members if m["membership_type"] == filter_type]
            
            if filter_status != "All":
                status = filter_status.lower()
                filtered_members = [m for m in filtered_members if m["status"] == status]
            
            # Display members
            for member in filtered_members:
                with st.expander(f"👤 {member['name']} ({member['membership_type']})"):
                    col1, col2, col3 = st.columns([2, 1, 1])
                    
                    with col1:
                        st.write(f"**Member ID:** {member['id']}")
                        st.write(f"**Email:** {member['email']}")
                        st.write(f"**Phone:** {member['phone']}")
                        st.write(f"**Joined:** {member['join_date']}")
                        st.write(f"**Status:** {member['status'].upper()}")
                    
                    with col2:
                        st.metric("Books Borrowed", len(member['borrowed']))
                        st.metric("Fine Amount", f"${member.get('fine_amount', 0):.2f}")
                    
                    with col3:
                        if member['borrowed']:
                            st.write("**Currently Borrowed:**")
                            for book in member['borrowed']:
                                st.caption(f"• {book['title']}")
        else:
            st.info("No members registered yet.")

# ================== TRANSACTIONS ==================
elif menu == "🔄 Transactions":
    st.header("🔄 Transaction Management")
    
    tab1, tab2, tab3 = st.tabs(["📤 Borrow Book", "📥 Return Book", "📜 Transaction History"])
    
    with tab1:
        st.subheader("Borrow Book")
        
        col1, col2 = st.columns(2)
        
        with col1:
            if Library.data["members"]:
                member_options = {f"{m['name']} ({m['id']})": m['id'] for m in Library.data["members"] if m['status'] == 'active'}
                selected_member = st.selectbox("👤 Select Member", list(member_options.keys()))
                member_id = member_options[selected_member]
                
                # Show member info
                member = next(m for m in Library.data["members"] if m["id"] == member_id)
                st.info(f"📚 Currently borrowed: {len(member['borrowed'])}/{Library.data['settings']['max_books_per_member']}")
                if member.get('fine_amount', 0) > 0:
                    st.warning(f"⚠️ Outstanding fine: ${member['fine_amount']:.2f}")
            else:
                st.warning("No active members found")
        
        with col2:
            available_books = [b for b in Library.data["books"] if b["available_copies"] > 0]
            if available_books:
                book_options = {f"{b['title']} by {b['author']} ({b['id']})": b['id'] for b in available_books}
                selected_book = st.selectbox("📖 Select Book", list(book_options.keys()))
                book_id = book_options[selected_book]
                
                # Show book info
                book = next(b for b in Library.data["books"] if b["id"] == book_id)
                st.info(f"✅ Available copies: {book['available_copies']}/{book['total_copies']}")
            else:
                st.warning("No books available for borrowing")
        
        if st.button("📤 Borrow Book", type="primary"):
            if Library.data["members"] and available_books:
                success, message = Library.borrow_book(member_id, book_id)
                if success:
                    st.success(f"✅ {message}")
                    st.info(f"📅 Due date: {(datetime.now() + timedelta(days=Library.data['settings']['borrow_days'])).strftime('%Y-%m-%d')}")
                    st.balloons()
                else:
                    st.error(f"❌ {message}")
    
    with tab2:
        st.subheader("Return Book")
        
        if Library.data["members"]:
            members_with_books = [m for m in Library.data["members"] if m['borrowed']]
            
            if members_with_books:
                member_options = {f"{m['name']} ({m['id']})": m['id'] for m in members_with_books}
                selected_member = st.selectbox("👤 Select Member", list(member_options.keys()), key="return_member")
                member_id = member_options[selected_member]
                
                member = next(m for m in Library.data["members"] if m["id"] == member_id)
                
                book_options = {f"{b['title']} (Due: {b['due_date']})": b['book_id'] for b in member['borrowed']}
                selected_book = st.selectbox("📖 Select Book to Return", list(book_options.keys()))
                book_id = book_options[selected_book]
                
                # Show due date info
                borrowed_book = next(b for b in member['borrowed'] if b['book_id'] == book_id)
                due_date = datetime.strptime(borrowed_book['due_date'], "%Y-%m-%d")
                days_until_due = (due_date - datetime.now()).days
                
                if days_until_due < 0:
                    st.error(f"⚠️ Overdue by {abs(days_until_due)} days! Fine: ${abs(days_until_due) * Library.data['settings']['fine_per_day']:.2f}")
                elif days_until_due == 0:
                    st.warning("⚠️ Due today!")
                else:
                    st.info(f"✅ {days_until_due} days remaining")
                
                if st.button("📥 Return Book", type="primary"):
                    success, message, fine = Library.return_book(member_id, book_id)
                    if success:
                        st.success(f"✅ {message}")
                        if fine > 0:
                            st.warning(f"💰 Fine charged: ${fine:.2f}")
                        st.balloons()
                    else:
                        st.error(f"❌ {message}")
            else:
                st.info("No members have borrowed books")
        else:
            st.warning("No members found")
    
    with tab3:
        st.subheader("Transaction History")
        
        if Library.data["transactions"]:
            col1, col2 = st.columns(2)
            with col1:
                filter_action = st.selectbox("Filter by Action", ["All", "Borrow", "Return"])
            with col2:
                show_count = st.slider("Show recent transactions", 5, 50, 20)
            
            transactions = Library.data["transactions"][-show_count:]
            
            if filter_action != "All":
                transactions = [t for t in transactions if t["action"] == filter_action.lower()]
            
            # Convert to DataFrame
            df = pd.DataFrame(transactions)
            if not df.empty:
                df = df[["id", "member_id", "book_id", "action", "date", "fine"]]
                df["fine"] = df["fine"].apply(lambda x: f"${x:.2f}")
                st.dataframe(df, use_container_width=True)
            else:
                st.info("No transactions found")
        else:
            st.info("No transactions yet")


# ================== REPORTS & ANALYTICS ==================
elif menu == "📊 Reports & Analytics":
    st.header("📊 Reports & Analytics")
    
    tab1, tab2, tab3 = st.tabs(["📈 Statistics", "🔝 Popular Books", "💰 Fine Report"])
    
    # -------- TAB 1: STATISTICS --------
    with tab1:
        st.subheader("Library Statistics")
        
        stats = Library.get_statistics()
        
        col1, col2, col3 = st.columns(3)
        with col1:
            st.metric("📚 Total Books", stats["total_books"])
            st.metric("📖 Available Books", stats["available_books"])
        
        with col2:
            st.metric("👥 Total Members", stats["total_members"])
            st.metric("✅ Active Members", stats["active_members"])
        
        with col3:
            st.metric("🔄 Total Transactions", stats["total_transactions"])
            st.metric("💰 Total Fines", f"${stats['total_fines']:.2f}")

    # -------- TAB 2: POPULAR BOOKS --------
    with tab2:
        st.subheader("Most Popular Books")
        
        if Library.data["books"]:
            sorted_books = sorted(
                Library.data["books"],
                key=lambda x: x.get("total_borrows", 0),
                reverse=True
            )[:10]
            
            df = pd.DataFrame(sorted_books)[
                ["title", "author", "category", "total_borrows"]
            ]
            
            fig = px.bar(
                df,
                x="total_borrows",
                y="title",
                orientation="h",
                title="Top Borrowed Books",
                labels={"total_borrows": "Times Borrowed", "title": "Book"}
            )
            st.plotly_chart(fig, use_container_width=True)
        else:
            st.info("No books data available")

    # -------- TAB 3: FINE REPORT --------
    with tab3:
        st.subheader("Fine Collection Report")
        
        members_with_fines = [
            m for m in Library.data["members"] if m.get("fine_amount", 0) > 0
        ]
        
        if members_with_fines:
            df = pd.DataFrame(members_with_fines)[
                ["id", "name", "email", "fine_amount"]
            ]
            df["fine_amount"] = df["fine_amount"].apply(lambda x: f"${x:.2f}")
            st.dataframe(df, use_container_width=True)
        else:
            st.success("✅ No pending fines!")
