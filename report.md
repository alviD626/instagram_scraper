# Instagram Scrapping 

## Summary
This project involves scraping posts from Instagram, utilizing the Instaloader library. Instaloader establishes a session using the Requests library, and then downloads metadata of target user’s posts iteratively. Subsequently, this metadata undergoes processing to extract essential data and images. The project incorporates a multi-threaded download capability (using multiple accounts for downloading) , enabling simultaneous scrapping of multiple target users' accounts.

Two distinct services are implemented for the project: one for downloading posts from new users and another for updating recent posts of existing users. These services are scheduled periodically to execute scraping tasks. Additionally, APIs are provided for initiating the download processes instantly. 

## Technologies Used
* Programming Language: Python
* Web Framework: FastAPI
* Database: PostgreSQL, Elastic Search, AWS's S3
* Web Scraping: Requests
* Deployment: Docker


## Endpoints:
* POST /add_instagram_user : to add target usernames with the date upto which posts will be downloaded
* POST /schedule_new_users_posts_downloader : to schedule **newUserPostDownloader** task to download the new target users posts
* POST /schedule_recent_posts_downloader : to schedule **recentPostDownloader** task to download and update likes and comment of  the recent posts of target users posts
* GET /start_new_user_post_downloader : to instantly start **newUserPostDownloader** as background task to download newly added target users post
* GET /start_recent_post_downloader : to instantly start **recentPostDownloader** as  background task to download and update likes and comment of  the recent posts of target users posts

## Workflow

* **add_instagram_user** : When adding a new target user, if the username doesn't exist or already exits it will return HTTP 400 errors. Otherwise, it will add the target user to PostgreSQL's instagramscrap database's user table. 
* **newUserPostDownloader**: It will run the `newUserPostDownloadWorker` function  multi-threadly by opening a thread for each instagram account provided for download task. `newUserPostDownloadWorker` will login into instagram at first. Then it will pop one target username from target usernames and will download this users posts of last 7 days using `download_new_user_posts` function. `download_new_user_posts` use's instaloaders functionality get all the post references through iterator and then download the related posts after filtering.
 

* **recentPostDownloader** : This functions also works in simillar way as `newUserPostDownloader`, but instead of running `download_new_user_posts` it runs `download_recent_posts` which downloads and updates likes and comment count of last 7 days of existing users. 

* **download_new_user_posts**: It creates a profile object for target username and creates a posts iterator using instaloader. For each post within date range, it calls `process_and_upload_post` for the the post. `process_and_upload_post` creates  a json file of desired data from meta data. It also uploads the photos to S3 bucket and inserts the links in the json file. Then the json file is uploaded to elastic search.

* **download_recent_posts** : This function has two tasks. Downloading the new posts from user and for recent posts (within a defined range) which has already been downloaded, it inserts the current like and comment count the json file in Elastic Search.




## Databases
### PostgreSQL

Database Name: instagramscrap

Description: The target users info and history of scrapping tasks are stored in this DB.

#### Table: USERS
##### Description:

The "USERS" table stores information about users, including their usernames, last download timestamp, timestamp of the last download activity, user type, and whether the user is new or not.

##### Columns
* username: VARCHAR(255) (Primary Key) - target username.
* lastDownload: TIMESTAMP - Timestamp indicating the last time this user's post was downloaded.
* downloadedSince: TIMESTAMP - Timestamp indicating upto which date the posts to be downloaded.
* userType: VARCHAR(255) - Type of user.
* isNew: BOOL - Indicates whether the user is new or not.


#### Table: history
##### Description:
The "history" table stores information about Instagram post downloading tasks, including the type of run (new user's post download or ), start and end times of the tasks, the number of users, posts, updates, and images involved in each task, and whether the task is completed or not.


##### Columns
* id: SERIAL (Primary Key) - Unique identifier for each record in the table.
* runType: VARCHAR(20) - Type of run, newUserPosts  or recentPosts
* startTime: TIMESTAMP - Timestamp indicating the start time of the run.
* endTime: TIMESTAMP - Timestamp indicating the end time of the run.
* userCount: INTEGER (Default: 0) - Number of users involved in the run.
* postCount: INTEGER (Default: 0) - Number of posts involved in the run.
* updateCount: INTEGER (Default: NULL) - Number of updates involved in the run.
* imageCount: INTEGER (Default: 0) - Number of images involved in the run.
* isCompleted: BOOL (Default: FALSE) - Indicates whether the run is completed or not.

### S3 Bucket
The image links given in the meta-data expires after a time. So the photos are uploaded to S3 bucket. The images are uploaded in following path- `instagram/posts/YYYY/MM/username/postReference_imageNO.jpg`

### Elastic Search
The data in stored in elastic search in the following format-

- username: String representing the username of the poster.
- caption: String representing the caption of the post.
- hashtags: Array of strings representing hashtags used in the post.
- mentions: Array of strings representing mentions in the post.
- comments_count: Integer representing the count of comments on the post.
- upload_date: String representing the date and time when the post was uploaded in "YYYY-MM-DDTHH:MM:SS" format.
- likes_count: Integer representing the count of likes on the post.
- post_ref: String representing a reference or ID for the post.
- image_links: Array of strings representing links to images associated with the post. These should be formatted as URIs.
- location: String representing the location of the post, or null if no location is specified.


