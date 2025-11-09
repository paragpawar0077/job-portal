from flask import Flask, render_template, request, redirect, url_for, flash
from flask_pymongo import PyMongo
from bson import ObjectId
import pandas as pd
import os

app = Flask(__name__)
app.secret_key = '9529'  # Required for flash messages

# MongoDB Configuration
app.config["MONGO_URI"] = "mongodb://localhost:27017/job_portal"
mongo = PyMongo(app)

# Access collections
jobs_collection = mongo.db.jobs
companies_collection = mongo.db.companies

# Folder to save uploaded files
UPLOAD_FOLDER = "uploads"
app.config["UPLOAD_FOLDER"] = UPLOAD_FOLDER
os.makedirs(UPLOAD_FOLDER, exist_ok=True)


def serialize_job(job):
    """Convert MongoDB document to JSON-serializable format"""
    if job:
        job['_id'] = str(job['_id'])
    return job


@app.route('/')
def home():
    try:
        jobs = list(jobs_collection.find().limit(20))
        jobs = [serialize_job(job) for job in jobs]
        return render_template('index.html', jobs=jobs)
    except Exception as e:
        flash(f'Error loading jobs: {str(e)}', 'error')
        return render_template('index.html', jobs=[])


@app.route('/upload')
def upload_page():
    return render_template('upload.html')


@app.route('/jobs_page')
def jobs_page():
    try:
        # Get filter parameters
        search = request.args.get('search', '').strip()
        location = request.args.get('location', '').strip()
        company = request.args.get('company', '').strip()
        
        filter_query = {}
        
        # Build dynamic MongoDB query
        if search:
            filter_query['job_title'] = {'$regex': search, '$options': 'i'}
        if location:
            filter_query['location'] = {'$regex': location, '$options': 'i'}
        if company:
            filter_query['company'] = {'$regex': company, '$options': 'i'}

        jobs_data = list(jobs_collection.find(filter_query))
        jobs_data = [serialize_job(job) for job in jobs_data]

        # Get unique values for dropdowns
        all_jobs = list(jobs_collection.find({}, {'location': 1, 'company': 1}))
        locations = sorted({job.get('location', '') for job in all_jobs if job.get('location')})
        companies = sorted({job.get('company', '') for job in all_jobs if job.get('company')})

        return render_template('jobs.html', jobs=jobs_data, locations=locations, companies=companies)
    except Exception as e:
        flash(f'Error loading jobs: {str(e)}', 'error')
        return render_template('jobs.html', jobs=[], locations=[], companies=[])


@app.route('/upload', methods=['POST'])
def upload_csv():
    try:
        if 'file' not in request.files:
            flash('No file uploaded', 'error')
            return redirect(url_for('upload_page'))

        file = request.files['file']
        if file.filename == '':
            flash('No file selected', 'error')
            return redirect(url_for('upload_page'))

        if not file.filename.endswith('.csv'):
            flash('Please upload a CSV file', 'error')
            return redirect(url_for('upload_page'))

        # Save file
        filepath = os.path.join(app.config["UPLOAD_FOLDER"], file.filename)
        file.save(filepath)

        # Read CSV and insert into MongoDB
        df = pd.read_csv(filepath)
        
        # Clean data
        df = df.dropna(how='all')  # Remove empty rows
        data = df.to_dict(orient="records")
        
        if data:
            jobs_collection.insert_many(data)
            flash(f'Successfully uploaded {len(data)} jobs!', 'success')
        else:
            flash('No valid data found in CSV', 'warning')

        # Optional: Remove file after processing
        # os.remove(filepath)

        return redirect(url_for('home'))
        
    except Exception as e:
        flash(f'Error uploading file: {str(e)}', 'error')
        return redirect(url_for('upload_page'))


@app.route('/job')
def job_detail(job_id):
    try:
        job = jobs_collection.find_one({'_id': ObjectId(job_id)})
        if job:
            job = serialize_job(job)
            return render_template('job_detail.html', job=job)
        else:
            flash('Job not found', 'error')
            return redirect(url_for('home'))
    except Exception as e:
        flash(f'Error loading job: {str(e)}', 'error')
        return redirect(url_for('home'))


if __name__ == '__main__':
    app.run(debug=True, host='0.0.0.0', port=5000)