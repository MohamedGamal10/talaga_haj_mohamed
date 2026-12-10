from flask import Flask, render_template, redirect, url_for, flash, request, jsonify
from flask_login import LoginManager, login_user, login_required, logout_user, current_user
from werkzeug.security import generate_password_hash, check_password_hash
from datetime import datetime
from forms import LoginForm, EntryForm, ExitForm, SellerForm, BuyerForm, PotatoTypeForm, ReportFilterForm, UserForm, EditUserForm
from models import db, User, PotatoType, Seller, Buyer, Entry, Exit
from functools import wraps
from flask_migrate import Migrate
import os

def convert_to_arabic_numerals(value):
    """Convert Latin digits to Arabic-Indic digits."""
    if value is None:
        return ""
    
    # Handle float formatting with 2 decimal places if it's a float
    if isinstance(value, float):
        value = "{:.2f}".format(value)
    
    # Convert to string if not already
    value = str(value)
    
    # Dictionary mapping Latin digits to Arabic-Indic digits
    arabic_numerals = {
        '0': '٠', '1': '١', '2': '٢', '3': '٣', '4': '٤',
        '5': '٥', '6': '٦', '7': '٧', '8': '٨', '9': '٩',
        '.': '.'  # Keep the decimal point as is
    }
    
    return ''.join(arabic_numerals.get(char, char) for char in str(value))

app = Flask(__name__)
app.config['SECRET_KEY'] = os.urandom(24)
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///potato_storage.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

# Register the Arabic numerals filter
app.jinja_env.filters['arabic_numerals'] = convert_to_arabic_numerals

# Initialize extensions
db.init_app(app)
migrate = Migrate(app, db)
login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = 'login'

# Add current date function for templates
@app.context_processor
def utility_processor():
    def now():
        return datetime.now()
    return dict(now=now)

@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))

@app.route('/')
@login_required
def index():
    return render_template('index.html')

@app.route('/login', methods=['GET', 'POST'])
def login():
    if current_user.is_authenticated:
        return redirect(url_for('index'))
    form = LoginForm()
    if form.validate_on_submit():
        user = User.query.filter_by(username=form.username.data).first()
        if user and user.check_password(form.password.data):
            login_user(user, remember=form.remember.data)
            user.last_login = datetime.utcnow()
            db.session.commit()
            next_page = request.args.get('next')
            return redirect(next_page) if next_page else redirect(url_for('index'))
        flash('اسم المستخدم أو كلمة المرور غير صحيحة', 'danger')
    return render_template('login.html', form=form)

@app.route('/logout')
@login_required
def logout():
    logout_user()
    return redirect(url_for('login'))

@app.route('/entries', methods=['GET', 'POST'])
@login_required
def entries():
    form = EntryForm()
    form.seller.choices = [(s.id, s.name) for s in Seller.query.all()]
    form.potato_type.choices = [(p.id, p.name) for p in PotatoType.query.all()]
    
    if form.validate_on_submit():
        entry = Entry(
            seller_id=form.seller.data,
            potato_type_id=form.potato_type.data,
            weight=form.weight.data,
            sacks_count=form.sacks_count.data,
            truck_number=form.truck_number.data,
            chamber_number=form.chamber_number.data,
            date=form.date.data,
            notes=form.notes.data
        )
        db.session.add(entry)
        db.session.commit()
        flash('تم إضافة دخول البطاطس بنجاح', 'success')
        return redirect(url_for('entries'))
    
    entries = Entry.query.order_by(Entry.date.desc()).all()
    return render_template('entries.html', form=form, entries=entries)

@app.route('/exits', methods=['GET', 'POST'])
@login_required
def exits():
    form = ExitForm()
    form.buyer.choices = [(b.id, b.name) for b in Buyer.query.all()]
    form.seller.choices = [(s.id, s.name) for s in Seller.query.all()]
    form.potato_type.choices = [(p.id, p.name) for p in PotatoType.query.all()]
    
    if form.validate_on_submit():
        exit = Exit(
            buyer_id=form.buyer.data,
            seller_id=form.seller.data,
            potato_type_id=form.potato_type.data,
            weight=form.weight.data,
            price_per_unit=form.price_per_unit.data,
            total_price=form.weight.data * form.price_per_unit.data,
            sacks_count=form.sacks_count.data,
            chamber_number=form.chamber_number.data,
            date=form.date.data,
            notes=form.notes.data
        )
        db.session.add(exit)
        db.session.commit()
        flash('تم إضافة خروج البطاطس بنجاح', 'success')
        return redirect(url_for('exits'))
    
    exits = Exit.query.order_by(Exit.date.desc()).all()
    return render_template('exits.html', form=form, exits=exits)

@app.route('/reports')
@login_required
def reports():
    # Get all entries and exits without filters
    entries = Entry.query.all()
    exits = Exit.query.all()
    
    # Calculate statistics
    total_entry_weight = sum(e.weight for e in entries)
    total_exit_weight = sum(e.weight for e in exits)
    total_entry_sacks = sum(e.sacks_count for e in entries)
    total_exit_sacks = sum(e.sacks_count for e in exits)
    total_sales = sum(e.total_price for e in exits)
    avg_price = total_sales / total_exit_weight if total_exit_weight > 0 else 0
    
    # Calculate highest and lowest prices
    prices = [e.price_per_unit for e in exits]
    highest_price = max(prices) if prices else 0
    lowest_price = min(prices) if prices else 0
    
    # Calculate potato type distribution with remaining sacks
    potato_distribution = {}
    for entry in entries:
        potato_type = entry.potato_type.name
        if potato_type not in potato_distribution:
            potato_distribution[potato_type] = {
                'weight': 0,
                'entry_sacks': 0,
                'exit_sacks': 0
            }
        potato_distribution[potato_type]['weight'] += entry.weight
        potato_distribution[potato_type]['entry_sacks'] += entry.sacks_count
    
    for exit in exits:
        potato_type = exit.potato_type.name
        if potato_type in potato_distribution:
            potato_distribution[potato_type]['weight'] -= exit.weight
            potato_distribution[potato_type]['exit_sacks'] += exit.sacks_count
    
    # Calculate percentages and remaining sacks
    total_weight = sum(data['weight'] for data in potato_distribution.values())
    if total_weight > 0:
        for potato_type in potato_distribution:
            potato_distribution[potato_type]['percentage'] = (potato_distribution[potato_type]['weight'] / total_weight) * 100
            potato_distribution[potato_type]['remaining_sacks'] = (
                potato_distribution[potato_type]['entry_sacks'] - 
                potato_distribution[potato_type]['exit_sacks']
            )
    
    return render_template('reports.html',
                         entries=entries,
                         exits=exits,
                         total_entry_weight=total_entry_weight,
                         total_exit_weight=total_exit_weight,
                         total_entry_sacks=total_entry_sacks,
                         total_exit_sacks=total_exit_sacks,
                         total_sales=total_sales,
                         avg_price=avg_price,
                         highest_price=highest_price,
                         lowest_price=lowest_price,
                         potato_distribution=potato_distribution)

@app.route('/admin')
@login_required
def admin():
    if not current_user.is_admin():
        flash('غير مصرح لك بالدخول إلى لوحة الإدارة', 'danger')
        return redirect(url_for('index'))
    
    sellers = Seller.query.all()
    buyers = Buyer.query.all()
    potato_types = PotatoType.query.all()
    
    return render_template('admin.html',
                         sellers=sellers,
                         buyers=buyers,
                         potato_types=potato_types,
                         seller_form=SellerForm(),
                         buyer_form=BuyerForm(),
                         potato_type_form=PotatoTypeForm())

@app.route('/admin/seller/add', methods=['POST'])
@login_required
def add_seller():
    if not current_user.is_admin:
        return jsonify({'error': 'غير مصرح'}), 403
    
    form = SellerForm()
    if form.validate_on_submit():
        seller = Seller(name=form.name.data, phone=form.phone.data)
        db.session.add(seller)
        db.session.commit()
        flash('تم إضافة البائع بنجاح', 'success')
    return redirect(url_for('admin'))

@app.route('/admin/buyer/add', methods=['POST'])
@login_required
def add_buyer():
    if not current_user.is_admin:
        return jsonify({'error': 'غير مصرح'}), 403
    
    form = BuyerForm()
    if form.validate_on_submit():
        buyer = Buyer(name=form.name.data, phone=form.phone.data)
        db.session.add(buyer)
        db.session.commit()
        flash('تم إضافة المشتري بنجاح', 'success')
    return redirect(url_for('admin'))

@app.route('/admin/potato_type/add', methods=['POST'])
@login_required
def add_potato_type():
    if not current_user.is_admin:
        return jsonify({'error': 'غير مصرح'}), 403
    
    form = PotatoTypeForm()
    if form.validate_on_submit():
        potato_type = PotatoType(name=form.name.data)
        db.session.add(potato_type)
        db.session.commit()
        flash('تم إضافة نوع البطاطس بنجاح', 'success')
    return redirect(url_for('admin'))

@app.route('/admin/seller/edit', methods=['POST'])
@login_required
def edit_seller():
    if not current_user.is_admin:
        return jsonify({'error': 'غير مصرح'}), 403
    
    form = SellerForm()
    if form.validate_on_submit():
        seller = Seller.query.get_or_404(request.form.get('seller_id'))
        seller.name = form.name.data
        seller.phone = form.phone.data
        db.session.commit()
        flash('تم تعديل البائع بنجاح', 'success')
    return redirect(url_for('admin'))

@app.route('/admin/seller/delete/<int:seller_id>')
@login_required
def delete_seller(seller_id):
    if not current_user.is_admin:
        return jsonify({'error': 'غير مصرح'}), 403
    
    seller = Seller.query.get_or_404(seller_id)
    db.session.delete(seller)
    db.session.commit()
    flash('تم حذف البائع بنجاح', 'success')
    return redirect(url_for('admin'))

@app.route('/admin/buyer/edit', methods=['POST'])
@login_required
def edit_buyer():
    if not current_user.is_admin:
        return jsonify({'error': 'غير مصرح'}), 403
    
    form = BuyerForm()
    if form.validate_on_submit():
        buyer = Buyer.query.get_or_404(request.form.get('buyer_id'))
        buyer.name = form.name.data
        buyer.phone = form.phone.data
        db.session.commit()
        flash('تم تعديل المشتري بنجاح', 'success')
    return redirect(url_for('admin'))

@app.route('/admin/buyer/delete/<int:buyer_id>')
@login_required
def delete_buyer(buyer_id):
    if not current_user.is_admin:
        return jsonify({'error': 'غير مصرح'}), 403
    
    buyer = Buyer.query.get_or_404(buyer_id)
    db.session.delete(buyer)
    db.session.commit()
    flash('تم حذف المشتري بنجاح', 'success')
    return redirect(url_for('admin'))

@app.route('/admin/potato_type/edit', methods=['POST'])
@login_required
def edit_potato_type():
    if not current_user.is_admin:
        return jsonify({'error': 'غير مصرح'}), 403
    
    form = PotatoTypeForm()
    if form.validate_on_submit():
        potato_type = PotatoType.query.get_or_404(request.form.get('potato_type_id'))
        potato_type.name = form.name.data
        db.session.commit()
        flash('تم تعديل نوع البطاطس بنجاح', 'success')
    return redirect(url_for('admin'))

@app.route('/admin/potato_type/delete/<int:potato_type_id>')
@login_required
def delete_potato_type(potato_type_id):
    if not current_user.is_admin:
        return jsonify({'error': 'غير مصرح'}), 403
    
    potato_type = PotatoType.query.get_or_404(potato_type_id)
    db.session.delete(potato_type)
    db.session.commit()
    flash('تم حذف نوع البطاطس بنجاح', 'success')
    return redirect(url_for('admin'))

@app.route('/reports/seller')
@login_required
def seller_report():
    # Get filter parameters
    seller_id = request.args.get('seller_id', type=int)
    start_date = request.args.get('start_date', None)
    end_date = request.args.get('end_date', None)
    
    # Convert string dates to datetime objects if present
    if start_date:
        start_date = datetime.strptime(start_date, '%Y-%m-%d')
    if end_date:
        end_date = datetime.strptime(end_date, '%Y-%m-%d')
        # Set end_date to end of day
        end_date = end_date.replace(hour=23, minute=59, second=59)
    
    # Get all sellers for dropdown
    sellers = Seller.query.order_by(Seller.name).all()
    
    # Base queries
    entries_query = Entry.query
    exits_query = Exit.query
    
    # Apply filters
    if seller_id:
        entries_query = entries_query.filter_by(seller_id=seller_id)
        exits_query = exits_query.filter_by(seller_id=seller_id)
    
    if start_date:
        entries_query = entries_query.filter(Entry.date >= start_date)
        exits_query = exits_query.filter(Exit.date >= start_date)
    
    if end_date:
        entries_query = entries_query.filter(Entry.date <= end_date)
        exits_query = exits_query.filter(Exit.date <= end_date)
    
    # Get records ordered by date
    entries = entries_query.order_by(Entry.date.desc()).all()
    exits = exits_query.order_by(Exit.date.desc()).all()
    
    # Calculate statistics
    entry_stats = {
        'total_weight': sum(entry.weight for entry in entries),
        'total_sacks': sum(entry.sacks_count for entry in entries)
    }
    
    exit_stats = {
        'total_weight': sum(exit.weight for exit in exits),
        'total_sacks': sum(exit.sacks_count for exit in exits),
        'total_price': sum(exit.total_price for exit in exits)
    }
    
    # Calculate remaining inventory
    remaining_stats = {
        'weight': entry_stats['total_weight'] - exit_stats['total_weight'],
        'sacks': entry_stats['total_sacks'] - exit_stats['total_sacks']
    }
    
    # Group by potato type for summary (entry + exit data)
    potato_summary = {}
    # Initialize with entries
    for entry in entries:
        potato_type = entry.potato_type.name
        if potato_type not in potato_summary:
            potato_summary[potato_type] = {
                'weight': 0,                # entry weight
                'sacks': 0,                 # entry sacks
                'operations': 0,            # entry operations count
                'exit_weight': 0,           # exit weight
                'exit_sacks': 0,            # exit sacks
                'exit_operations': 0,       # exit operations count
                'remaining_weight': 0,      # computed later
                'remaining_sacks': 0        # computed later
            }
        potato_summary[potato_type]['weight'] += entry.weight
        potato_summary[potato_type]['sacks'] += entry.sacks_count
        potato_summary[potato_type]['operations'] += 1
    
    # Aggregate exits per type
    for x in exits:
        potato_type = x.potato_type.name
        if potato_type not in potato_summary:
            potato_summary[potato_type] = {
                'weight': 0,
                'sacks': 0,
                'operations': 0,
                'exit_weight': 0,
                'exit_sacks': 0,
                'exit_operations': 0,
                'remaining_weight': 0,
                'remaining_sacks': 0
            }
        potato_summary[potato_type]['exit_weight'] += x.weight
        potato_summary[potato_type]['exit_sacks'] += x.sacks_count
        potato_summary[potato_type]['exit_operations'] += 1
    
    # Compute remaining per type
    for t, stats in potato_summary.items():
        stats['remaining_weight'] = stats['weight'] - stats['exit_weight']
        stats['remaining_sacks'] = stats['sacks'] - stats['exit_sacks']
    
    return render_template('reports/seller_report.html',
                         sellers=sellers,
                         selected_seller_id=seller_id,
                         start_date=start_date,
                         end_date=end_date,
                         entries=entries,
                         exits=exits,
                         entry_stats=entry_stats,
                         exit_stats=exit_stats,
                         remaining_stats=remaining_stats,
                         potato_summary=potato_summary)

@app.route('/reports/buyer')
@login_required
def buyer_report():
    # Get filter parameters
    buyer_id = request.args.get('buyer_id', type=int)
    seller_id = request.args.get('seller_id', type=int)
    start_date = request.args.get('start_date', None)
    end_date = request.args.get('end_date', None)
    
    # Convert string dates to datetime objects if present
    if start_date:
        start_date = datetime.strptime(start_date, '%Y-%m-%d')
    if end_date:
        end_date = datetime.strptime(end_date, '%Y-%m-%d')
        # Set end_date to end of day
        end_date = end_date.replace(hour=23, minute=59, second=59)
    
    # Get all buyers for dropdown
    buyers = Buyer.query.order_by(Buyer.name).all()
    
    # Get all sellers for dropdown
    sellers = Seller.query.order_by(Seller.name).all()
    
    # Base query for exits
    exits_query = Exit.query
    
    # Apply filters
    if buyer_id:
        exits_query = exits_query.filter_by(buyer_id=buyer_id)
    if seller_id:
        exits_query = exits_query.filter_by(seller_id=seller_id)
    if start_date:
        exits_query = exits_query.filter(Exit.date >= start_date)
    if end_date:
        exits_query = exits_query.filter(Exit.date <= end_date)
    
    # Get records ordered by date
    exits = exits_query.order_by(Exit.date.desc()).all()
    
    # Calculate statistics
    stats = {
        'total_weight': sum(exit.weight for exit in exits),
        'total_sacks': sum(exit.sacks_count for exit in exits),
        'total_price': sum(exit.total_price for exit in exits)
    }
    
    # Calculate average price if there are exits
    if stats['total_weight'] > 0:
        stats['avg_price'] = stats['total_price'] / stats['total_weight']
    else:
        stats['avg_price'] = 0
    
    # Group by potato type for summary
    potato_summary = {}
    for exit in exits:
        potato_type = exit.potato_type.name
        if potato_type not in potato_summary:
            potato_summary[potato_type] = {
                'weight': 0,
                'sacks': 0,
                'total_price': 0
            }
        potato_summary[potato_type]['weight'] += exit.weight
        potato_summary[potato_type]['sacks'] += exit.sacks_count
        potato_summary[potato_type]['total_price'] += exit.total_price
    
    return render_template('reports/buyer_report.html',
                         buyers=buyers,
                         sellers=sellers,
                         selected_buyer_id=buyer_id,
                         selected_seller_id=seller_id,
                         start_date=start_date,
                         end_date=end_date,
                         exits=exits,
                         stats=stats,
                         potato_summary=potato_summary)

@app.route('/reports/date')
@login_required
def date_report():
    operation_type = request.args.get('operation_type', 'entries')
    start_date = request.args.get('start_date', None)
    end_date = request.args.get('end_date', None)
    
    # Convert string dates to datetime objects
    if start_date:
        start_date = datetime.strptime(start_date, '%Y-%m-%d')
    if end_date:
        end_date = datetime.strptime(end_date, '%Y-%m-%d')
        # Set end_date to end of day
        end_date = end_date.replace(hour=23, minute=59, second=59)
    
    # Base query
    if operation_type == 'entries':
        query = Entry.query
        if start_date:
            query = query.filter(Entry.date >= start_date)
        if end_date:
            query = query.filter(Entry.date <= end_date)
        
        entries = query.order_by(Entry.date.desc()).all()
        total_weight = sum(entry.weight for entry in entries)
        total_sacks = sum(entry.sacks_count for entry in entries)
        
        return render_template('reports/date_report.html',
                             operation_type=operation_type,
                             entries=entries,
                             start_date=start_date,  # Pass datetime object directly
                             end_date=end_date,      # Pass datetime object directly
                             total_weight=total_weight,
                             total_sacks=total_sacks)
    else:
        query = Exit.query
        if start_date:
            query = query.filter(Exit.date >= start_date)
        if end_date:
            query = query.filter(Exit.date <= end_date)
        
        exits = query.order_by(Exit.date.desc()).all()
        total_weight = sum(exit.weight for exit in exits)
        total_sacks = sum(exit.sacks_count for exit in exits)
        total_sales = sum(exit.total_price for exit in exits)
        avg_price = total_sales / total_weight if total_weight > 0 else 0
        
        return render_template('reports/date_report.html',
                             operation_type=operation_type,
                             exits=exits,
                             start_date=start_date,  # Pass datetime object directly
                             end_date=end_date,      # Pass datetime object directly
                             total_weight=total_weight,
                             total_sacks=total_sacks,
                             total_sales=total_sales,
                             avg_price=avg_price)

@app.route('/reports/chamber')
@login_required
def chamber_report():
    # Get the chamber number from query parameters
    selected_chamber = request.args.get('chamber', type=int)
    seller_id = request.args.get('seller_id', type=int)
    
    # Get all sellers for dropdown
    sellers = Seller.query.order_by(Seller.name).all()
    
    if selected_chamber:
        # Query entries and exits for the specified chamber
        entries_query = Entry.query.filter_by(chamber_number=selected_chamber)
        exits_query = Exit.query.filter_by(chamber_number=selected_chamber)
        
        if seller_id:
            entries_query = entries_query.filter_by(seller_id=seller_id)
            exits_query = exits_query.filter_by(seller_id=seller_id)
        
        entries = entries_query.order_by(Entry.date.desc()).all()
        exits = exits_query.order_by(Exit.date.desc()).all()
        
        # Calculate statistics
        total_entry_weight = sum(entry.weight for entry in entries)
        total_exit_weight = sum(exit.weight for exit in exits)
        total_entry_sacks = sum(entry.sacks_count for entry in entries)
        total_exit_sacks = sum(exit.sacks_count for exit in exits)
    else:
        entries = []
        exits = []
        total_entry_weight = 0
        total_exit_weight = 0
        total_entry_sacks = 0
        total_exit_sacks = 0
    
    # Get unique chamber numbers for the dropdown
    chamber_numbers = db.session.query(Entry.chamber_number).union(
        db.session.query(Exit.chamber_number)
    ).filter(Entry.chamber_number.isnot(None)).distinct().order_by(Entry.chamber_number).all()
    
    chambers = [num[0] for num in chamber_numbers if num[0] is not None]
    
    return render_template('reports/chamber_report.html',
                         selected_chamber=selected_chamber,
                         chambers=chambers,
                         sellers=sellers,
                         selected_seller_id=seller_id,
                         entries=entries,
                         exits=exits,
                         total_entry_weight=total_entry_weight,
                         total_exit_weight=total_exit_weight,
                         total_entry_sacks=total_entry_sacks,
                         total_exit_sacks=total_exit_sacks)

@app.route('/reports/potato_type')
@login_required
def potato_type_report():
    # Get filter parameters
    selected_type = request.args.get('type', type=str)
    
    # Get all potato types from both entries and exits
    potato_types = db.session.query(PotatoType.name).distinct().order_by(PotatoType.name).all()
    potato_types = [type[0] for type in potato_types if type[0] is not None]
    
    # Base queries for entries and exits
    entries_query = Entry.query.join(PotatoType)
    exits_query = Exit.query.join(PotatoType)
    
    # Apply filters
    if selected_type:
        entries_query = entries_query.filter(PotatoType.name == selected_type)
        exits_query = exits_query.filter(PotatoType.name == selected_type)
    
    # Get entries and exits ordered by date
    entries = entries_query.order_by(Entry.date.desc()).all()
    exits = exits_query.order_by(Exit.date.desc()).all()
    
    # Calculate statistics
    total_entry_weight = sum(entry.weight for entry in entries)
    total_entry_sacks = sum(entry.sacks_count for entry in entries)
    total_exit_weight = sum(exit.weight for exit in exits)
    total_exit_sacks = sum(exit.sacks_count for exit in exits)
    
    # Calculate remaining quantities
    remaining_weight = total_entry_weight - total_exit_weight
    remaining_sacks = total_entry_sacks - total_exit_sacks
    
    # Group entries and exits by potato type for summary
    potato_summary = {}
    
    # Process entries
    for entry in entries:
        potato_type = entry.potato_type.name
        if potato_type not in potato_summary:
            potato_summary[potato_type] = {
                'entry_weight': 0,
                'entry_sacks': 0,
                'exit_weight': 0,
                'exit_sacks': 0
            }
        potato_summary[potato_type]['entry_weight'] += entry.weight
        potato_summary[potato_type]['entry_sacks'] += entry.sacks_count
    
    # Process exits
    for exit in exits:
        potato_type = exit.potato_type.name
        if potato_type not in potato_summary:
            potato_summary[potato_type] = {
                'entry_weight': 0,
                'entry_sacks': 0,
                'exit_weight': 0,
                'exit_sacks': 0
            }
        potato_summary[potato_type]['exit_weight'] += exit.weight
        potato_summary[potato_type]['exit_sacks'] += exit.sacks_count
    
    # Calculate remaining quantities for each type
    for potato_type in potato_summary:
        stats = potato_summary[potato_type]
        stats['remaining_weight'] = stats['entry_weight'] - stats['exit_weight']
        stats['remaining_sacks'] = stats['entry_sacks'] - stats['exit_sacks']
    
    return render_template('reports/potato_type_report.html',
                         potato_types=potato_types,
                         selected_type=selected_type,
                         entries=entries,
                         exits=exits,
                         total_entry_weight=total_entry_weight,
                         total_entry_sacks=total_entry_sacks,
                         total_exit_weight=total_exit_weight,
                         total_exit_sacks=total_exit_sacks,
                         remaining_weight=remaining_weight,
                         remaining_sacks=remaining_sacks,
                         potato_summary=potato_summary)

@app.route('/calculate_total', methods=['POST'])
def calculate_total():
    weight = float(request.form.get('weight', 0))
    price = float(request.form.get('price', 0))
    total = weight * price
    return jsonify({'total': total})

@app.route('/entries/edit', methods=['POST'])
@login_required
def edit_entry():
    form = EntryForm()
    form.seller.choices = [(s.id, s.name) for s in Seller.query.all()]
    form.potato_type.choices = [(p.id, p.name) for p in PotatoType.query.all()]
    
    if form.validate_on_submit():
        entry_id = request.form.get('entry_id')
        if not entry_id:
            flash('خطأ في تعديل دخول البطاطس', 'danger')
            return redirect(url_for('entries'))
            
        entry = Entry.query.get_or_404(entry_id)
        entry.seller_id = form.seller.data
        entry.potato_type_id = form.potato_type.data
        entry.weight = form.weight.data
        entry.sacks_count = form.sacks_count.data
        entry.truck_number = form.truck_number.data
        entry.chamber_number = form.chamber_number.data
        entry.date = form.date.data
        entry.notes = form.notes.data
        db.session.commit()
        flash('تم تعديل دخول البطاطس بنجاح', 'success')
    return redirect(url_for('entries'))

@app.route('/entries/delete/<int:entry_id>')
@login_required
def delete_entry(entry_id):
    entry = Entry.query.get_or_404(entry_id)
    db.session.delete(entry)
    db.session.commit()
    flash('تم حذف دخول البطاطس بنجاح', 'success')
    return redirect(url_for('entries'))

@app.route('/exits/edit', methods=['POST'])
@login_required
def edit_exit():
    form = ExitForm()
    form.buyer.choices = [(b.id, b.name) for b in Buyer.query.all()]
    form.seller.choices = [(s.id, s.name) for s in Seller.query.all()]
    form.potato_type.choices = [(p.id, p.name) for p in PotatoType.query.all()]
    
    if form.validate_on_submit():
        exit_id = request.form.get('exit_id')
        if not exit_id:
            flash('خطأ في تعديل خروج البطاطس', 'danger')
            return redirect(url_for('exits'))
        
        exit_record = Exit.query.get_or_404(exit_id)
        exit_record.buyer_id = form.buyer.data
        exit_record.seller_id = form.seller.data
        exit_record.potato_type_id = form.potato_type.data
        exit_record.weight = form.weight.data
        exit_record.price_per_unit = form.price_per_unit.data
        exit_record.total_price = form.weight.data * form.price_per_unit.data
        exit_record.sacks_count = form.sacks_count.data
        exit_record.chamber_number = form.chamber_number.data
        exit_record.date = form.date.data
        exit_record.notes = form.notes.data
        
        try:
            db.session.commit()
            flash('تم تعديل خروج البطاطس بنجاح', 'success')
        except Exception as e:
            db.session.rollback()
            flash('حدث خطأ أثناء تعديل خروج البطاطس', 'danger')
            print(f"Error updating exit record: {str(e)}")
            
    return redirect(url_for('exits'))

@app.route('/exits/delete/<int:exit_id>')
@login_required
def delete_exit(exit_id):
    exit = Exit.query.get_or_404(exit_id)
    db.session.delete(exit)
    db.session.commit()
    flash('تم حذف خروج البطاطس بنجاح', 'success')
    return redirect(url_for('exits'))

def admin_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not current_user.is_admin():
            flash('عذراً، هذه الصفحة متاحة فقط لمدير النظام', 'danger')
            return redirect(url_for('index'))
        return f(*args, **kwargs)
    return decorated_function

@app.route('/users')
@login_required
@admin_required
def users():
    users = User.query.all()
    form = UserForm()
    edit_form = EditUserForm()
    return render_template('users.html', users=users, form=form, edit_form=edit_form)

@app.route('/users/add', methods=['POST'])
@login_required
@admin_required
def add_user():
    form = UserForm()
    if form.validate_on_submit():
        if User.query.filter_by(username=form.username.data).first():
            flash('اسم المستخدم مستخدم بالفعل', 'danger')
            return redirect(url_for('users'))
        
        user = User(
            full_name=form.full_name.data,
            username=form.username.data,
            role=form.role.data
        )
        user.set_password(form.password.data)
        db.session.add(user)
        db.session.commit()
        flash('تم إضافة المستخدم بنجاح', 'success')
    else:
        for field, errors in form.errors.items():
            for error in errors:
                flash(error, 'danger')
    return redirect(url_for('users'))

@app.route('/users/<int:user_id>/edit', methods=['POST'])
@login_required
@admin_required
def edit_user(user_id):
    user = User.query.get_or_404(user_id)
    form = EditUserForm()
    
    if form.validate_on_submit():
        user.full_name = form.full_name.data
        user.role = form.role.data
        
        if form.password.data:
            user.set_password(form.password.data)
        
        db.session.commit()
        flash('تم تحديث بيانات المستخدم بنجاح', 'success')
    else:
        for field, errors in form.errors.items():
            for error in errors:
                flash(error, 'danger')
    
    return redirect(url_for('users'))

@app.route('/users/<int:user_id>/delete', methods=['POST'])
@login_required
@admin_required
def delete_user(user_id):
    user = User.query.get_or_404(user_id)
    if user.id == current_user.id:
        flash('لا يمكنك حذف حسابك الحالي', 'danger')
        return redirect(url_for('users'))
    
    db.session.delete(user)
    db.session.commit()
    flash('تم حذف المستخدم بنجاح', 'success')
    return redirect(url_for('users'))

# Update all routes to require authentication
def update_route_decorators():
    for endpoint in app.view_functions:
        if endpoint not in ['login', 'static']:
            view_func = app.view_functions[endpoint]
            if not hasattr(view_func, '_login_required'):
                app.view_functions[endpoint] = login_required(view_func)

update_route_decorators()

if __name__ == '__main__':
    with app.app_context():
        db.create_all()
        # Create admin user if it doesn't exist
        admin_user = User.query.filter_by(username='admin').first()
        if not admin_user:
            admin = User(
                username='admin',
                full_name='مدير النظام',
                role='admin'
            )
            admin.set_password('admin')
            db.session.add(admin)
            db.session.commit()
            print('Created admin user with username: admin and password: admin')
    app.run(debug=True) 